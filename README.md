# Projet final - API et interface de generation de legende

Ce projet contient une API FastAPI et une interface Streamlit simples pour charger une image et generer une legende.

Il respecte les exigences de l'enonce :

- page d'accueil pour les operateurs ;
- page de chargement d'une image ;
- page de prediction d'une legende ;
- API REST exposant un modele ;
- acces au modele protege par authentification ;
- renouvellement de token via un endpoint `/auth/refresh` ;
- documentation des endpoints et de l'architecture.

## Structure

```text
projet_final_api_interface/
  api/
    auth.py
    main.py
    model_service.py
    schemas.py
  ui/
    streamlit_app.py
  docs/
    MODEL_INTEGRATION.md
  requirements.txt
  .env.example
```

## Installation

Depuis le dossier `projet_final_api_interface` :

```bash
python -m venv .venv
```

Sur Windows PowerShell :

```powershell
.\.venv\Scripts\Activate.ps1
```

Puis installe les dependances :

```bash
pip install -r requirements.txt
```

## Lancer l'API

```bash
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Documentation automatique de l'API :

- Swagger : http://127.0.0.1:8000/docs
- ReDoc : http://127.0.0.1:8000/redoc

## Lancer l'interface Streamlit

Dans un deuxieme terminal :

```bash
streamlit run ui/streamlit_app.py
```

## Identifiants de test

Par defaut :

- utilisateur : `operator`
- mot de passe : `operator123`

Tu peux les modifier avec les variables d'environnement :

```bash
OPERATOR_USERNAME=mon_user
OPERATOR_PASSWORD=mon_mot_de_passe
JWT_SECRET_KEY=une_cle_secrete_longue
```

## Endpoints principaux

| Methode | Endpoint | Protection | Role |
|---|---|---:|---|
| GET | `/health` | Non | Verifie que l'API fonctionne |
| POST | `/auth/login` | Non | Retourne un access token et un refresh token |
| POST | `/auth/refresh` | Non | Renouvelle l'access token |
| GET | `/me` | Oui | Verifie l'utilisateur connecte |
| POST | `/predict` | Oui | Recoit une image et retourne une legende |

## Exemple avec curl

Connexion :

```bash
curl -X POST "http://127.0.0.1:8000/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"operator\",\"password\":\"operator123\"}"
```

Prediction :

```bash
curl -X POST "http://127.0.0.1:8000/predict" \
  -H "Authorization: Bearer TON_ACCESS_TOKEN" \
  -F "file=@image.jpg"
```

## Brancher ton modele

Le fichier important est :

```text
api/model_service.py
```

Pour le moment, il contient une prediction factice. Les instructions detaillees pour remplacer cette partie par ton vrai modele sont dans :

```text
docs/MODEL_INTEGRATION.md
```
