from io import BytesIO

from fastapi import HTTPException, UploadFile, status
from PIL import Image
import torch
import json
from pathlib import Path
from PIL import Image
from transformers import AutoImageProcessor, AutoModel
import heapq
import torch.nn as nn
import deepl 

auth_key = "03eb1ade-b3b0-4c53-9704-61acaa18f52c:fx"  # depuis https://www.deepl.com/account/summary translator = deepl.Translator(auth_key)
translator = deepl.Translator(auth_key)
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MODEL_VERSION = "placeholder-v1"


class Decoder2(nn.Module):
 
    def __init__(
        self,
        embed_size,
        hidden_size,
        vocab_size,
        img_embed_size,
        num_layers=2,
        dropout=0.3
    ):
        super().__init__()
 
        # Embedding des mots
        self.embed = nn.Embedding(vocab_size, embed_size)
 
        # Projection des features image
        self.image_proj = nn.Linear(img_embed_size, embed_size)
 
        # LSTM à 2 couches
        self.lstm = nn.LSTM(
            input_size=embed_size * 2,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout
        )
        self.dropout=nn.Dropout(dropout)
        # Couche de sortie
        self.fc = nn.Linear(hidden_size, vocab_size)
 
    def forward(self, features, captions):
        features = features.squeeze(1) if features.dim() == 3 else features
        # captions -> (B,L)
        word_embeddings = self.embed(captions)
 
        # image -> (B,E)
        image_embeddings = self.image_proj(features)
 
        # (B,1,E)
        image_embeddings = image_embeddings.unsqueeze(1)
 
        # (B,L,E)
        image_embeddings = image_embeddings.expand(
            -1,
            word_embeddings.size(1),
            -1
        )
 
        # concat mot + image
        lstm_input = torch.cat(
            [word_embeddings, image_embeddings],
            dim=2
        )

 
        outputs, _ = self.lstm(lstm_input)
        outputs=self.dropout(outputs)
        outputs = self.fc(outputs)
 
        return outputs

async def read_and_validate_image(file: UploadFile) -> Image.Image:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format non accepte. Utilisez une image JPEG, PNG ou WEBP.",
        )

    data = await file.read()

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier envoye est vide.",
        )

    try:
        image = Image.open(BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de lire l'image.",
        ) from exc

    return image


def generate_caption(image: Image.Image, filename: str) -> str:
    """Remplace cette fonction par l'appel a ton vrai modele."""
    width, height = image.size
    return (
        f"Image chargee avec succes ({width}x{height}). "
        "Legende factice : une scene est detectee dans l'image."
    )


 
# ---------- Chargement (à faire UNE SEULE FOIS, au démarrage de l'API) ----------
 
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
 
# Vocabulaire
with open(r"data\vocab.json", "r", encoding="utf-8") as f:
    vocab = json.load(f)
    idx_to_word = {int(k): v for k, v in vocab["idx_to_word"].items()}  # clés en int !
    word_to_idx = vocab["word_to_idx"]
 
# Encodeur DINOv2 (gelé)
dinov2_processor = AutoImageProcessor.from_pretrained("facebook/dinov2-base")
dinov2_model = AutoModel.from_pretrained("facebook/dinov2-base").to(device)
dinov2_model.eval()
for p in dinov2_model.parameters():
    p.requires_grad = False
 
# Décodeur LSTM
decoder = Decoder2(
    embed_size=256,
    hidden_size=256,
    vocab_size=len(word_to_idx),
    img_embed_size=768   # dinov2-base -> 768, adapte si besoin
)
decoder.load_state_dict(torch.load(r"data\best_lstm_dinov2_smooth (1).pkl", map_location=device))
decoder.to(device)
decoder.eval()
 
VALID_EXT = {".jpg", ".jpeg", ".png"}
 
 
# ---------- Fonctions ----------
 
def extract_dinov2_features(image):

 
    
    inputs = dinov2_processor(images=image, return_tensors="pt")
    inputs = {k: v.to(device) for k, v in inputs.items()}
 
    with torch.no_grad():
        outputs = dinov2_model(**inputs)
 
    # CLS token, on GARDE la dimension batch : (1, 768)
    image_embedding = outputs.last_hidden_state[:, 0, :]
    return image_embedding  # reste sur device, shape (1, 768)
 
 
def generate_caption_beam_search(model, features, idx_to_word, word_to_idx, beam_size=7, max_len=20, alpha=0.7):
    model.eval()
    features = features.to(device)
    start_idx = word_to_idx["<start>"]
    end_idx = word_to_idx["<end>"]
 
    beams = [(0.0, [start_idx])]
    completed = []
 
    with torch.no_grad():
        for _ in range(max_len):
            new_beams = []
            for score, seq in beams:
                if seq[-1] == end_idx:
                    completed.append((score, seq))
                    continue
                inputs = torch.tensor([seq], dtype=torch.long, device=device)
                outputs = model(features, inputs)
                probs = torch.softmax(outputs[0, -1], dim=-1)
                topk_probs, topk_idx = torch.topk(probs, beam_size)
                for i in range(beam_size):
                    next_word = topk_idx[i].item()
                    prob = topk_probs[i].item()
                    new_seq = seq + [next_word]
                    new_score = score + torch.log(torch.tensor(prob + 1e-9)).item()
                    new_beams.append((new_score, new_seq))
            beams = heapq.nlargest(beam_size, new_beams, key=lambda x: x[0])
            if not beams:
                break
        completed.extend(beams)
 
    def length_penalty(score, seq):
        return score / (len(seq) ** alpha)
 
    best_seq = max(completed, key=lambda x: length_penalty(x[0], x[1]))[1]
    words = [
        idx_to_word.get(idx, "<unk>")
        for idx in best_seq[1:]
        if idx not in {0, start_idx, end_idx}
    ]
    return " ".join(words)
 
 
def infer_caption(image, beam_size=4, max_len=20, alpha=0.7):
    """
    Fonction principale à appeler depuis l'API.
    image_path : str ou Path vers l'image.
    Retourne : str (légende générée).
    """
    features = extract_dinov2_features(image)   # (1, 768), sur device
    caption = generate_caption_beam_search(
        model=decoder,
        features=features,
        idx_to_word=idx_to_word,
        word_to_idx=word_to_idx,
        beam_size=beam_size,
        max_len=max_len,
        alpha=alpha
    )


    resultat = translator.translate_text(caption, target_lang="FR")     




    return resultat.text