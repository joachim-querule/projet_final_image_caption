import os
from typing import Any

import requests
import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


st.set_page_config(
    page_title="Generation de legende",
    layout="centered",
)


def init_session_state() -> None:
    st.session_state.setdefault("access_token", None)
    st.session_state.setdefault("refresh_token", None)
    st.session_state.setdefault("uploaded_image", None)
    st.session_state.setdefault("uploaded_image_name", None)
    st.session_state.setdefault("uploaded_image_type", None)
    st.session_state.setdefault("last_prediction", None)


def api_headers() -> dict[str, str]:
    if not st.session_state.access_token:
        return {}
    return {"Authorization": f"Bearer {st.session_state.access_token}"}


def login(username: str, password: str) -> tuple[bool, str]:
    try:
        response = requests.post(
            f"{API_BASE_URL}/auth/login",
            json={"username": username, "password": password},
            timeout=10,
        )
    except requests.RequestException as exc:
        return False, f"Impossible de contacter l'API : {exc}"

    if response.status_code != 200:
        return False, response.json().get("detail", "Connexion refusee.")

    data = response.json()
    st.session_state.access_token = data["access_token"]
    st.session_state.refresh_token = data["refresh_token"]
    return True, "Connexion reussie."


def refresh_access_token() -> tuple[bool, str]:
    if not st.session_state.refresh_token:
        return False, "Aucun refresh token disponible."

    try:
        response = requests.post(
            f"{API_BASE_URL}/auth/refresh",
            json={"refresh_token": st.session_state.refresh_token},
            timeout=10,
        )
    except requests.RequestException as exc:
        return False, f"Impossible de contacter l'API : {exc}"

    if response.status_code != 200:
        return False, response.json().get("detail", "Renouvellement refuse.")

    data = response.json()
    st.session_state.access_token = data["access_token"]
    st.session_state.refresh_token = data["refresh_token"]
    return True, "Token renouvelle."


def predict_caption() -> tuple[bool, str | dict[str, Any]]:
    if not st.session_state.uploaded_image:
        return False, "Chargez d'abord une image."

    files = {
        "file": (
            st.session_state.uploaded_image_name,
            st.session_state.uploaded_image,
            st.session_state.uploaded_image_type,
        )
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/predict",
            headers=api_headers(),
            files=files,
            timeout=30,
        )
    except requests.RequestException as exc:
        return False, f"Impossible de contacter l'API : {exc}"

    if response.status_code == 401:
        refreshed, message = refresh_access_token()
        if not refreshed:
            return False, message
        return predict_caption()

    if response.status_code != 200:
        try:
            error_detail = response.json().get("detail", response.text)
        except Exception:
            error_detail = response.text

        return False, f"Erreur pendant la prediction : {error_detail}"

    return True, response.json()


def render_sidebar() -> None:
    st.sidebar.title("Operateur")
    st.sidebar.caption(f"API : {API_BASE_URL}")

    if st.session_state.access_token:
        st.sidebar.success("Connecte")
        if st.sidebar.button("Se deconnecter"):
            st.session_state.access_token = None
            st.session_state.refresh_token = None
            st.rerun()
    else:
        with st.sidebar.form("login-form"):
            username = st.text_input("Utilisateur", value="operator")
            password = st.text_input("Mot de passe", type="password", value="operator123")
            submitted = st.form_submit_button("Connexion")

        if submitted:
            ok, message = login(username, password)
            if ok:
                st.sidebar.success(message)
                st.rerun()
            else:
                st.sidebar.error(message)


def page_home() -> None:
    st.title("Generation automatique de legende")
    st.write(
        "Cette interface permet a un operateur de charger une image, "
        "d'appeler l'API securisée, puis de recuperer une legende generée."
    )
    st.write("ce modèle est en phase de test et a été entrainé sur un petit jeu de données"
             " il peut donc générer des erreurs de légende")
    st.subheader("Parcours")
    st.markdown(
        """
        1. Connectez-vous avec le compte operateur.
        2. Allez sur **Chargement d'image**.
        3. Envoyez une image JPEG, PNG ou WEBP.
        4. Allez sur **Prediction** pour generer la legende.
        """
    )


def page_upload() -> None:
    st.title("Chargement d'une image")

    uploaded_file = st.file_uploader(
        "Choisissez une image",
        type=["jpg", "jpeg", "png", "webp"],
    )

    if uploaded_file is not None:
        image_bytes = uploaded_file.getvalue()
        st.session_state.uploaded_image = image_bytes
        st.session_state.uploaded_image_name = uploaded_file.name
        st.session_state.uploaded_image_type = uploaded_file.type
        st.image(image_bytes, caption=uploaded_file.name, use_column_width=True)
        st.success("Image chargee. Vous pouvez passer a la page Prediction.")
    elif st.session_state.uploaded_image:
        st.image(
            st.session_state.uploaded_image,
            caption=st.session_state.uploaded_image_name,
            use_column_width=True,
        )
        st.info("Une image est deja chargee en memoire.")


def page_prediction() -> None:
    st.title("Prediction d'une legende")

    if not st.session_state.access_token:
        st.warning("Connectez-vous d'abord dans la barre laterale.")
        return

    if not st.session_state.uploaded_image:
        st.warning("Chargez d'abord une image dans la page Chargement d'image.")
        return

    st.image(
        st.session_state.uploaded_image,
        caption=st.session_state.uploaded_image_name,
        use_column_width=True,
    )

    if st.button("Generer la legende", type="primary"):
        with st.spinner("Prediction en cours..."):
            ok, result = predict_caption()

        if ok and isinstance(result, dict):
            st.session_state.last_prediction = result
            st.success("Legende generee.")
        else:
            st.error(str(result))

    if st.session_state.last_prediction:
        prediction = st.session_state.last_prediction
        st.subheader("Resultat")
        st.write(prediction["caption"])
        st.caption(f"Modele : {prediction['model_version']}")


def main() -> None:
    init_session_state()
    render_sidebar()

    page = st.sidebar.radio(
        "Navigation",
        ["Accueil", "Chargement d'image", "Prediction"],
    )

    if page == "Accueil":
        page_home()
    elif page == "Chargement d'image":
        page_upload()
    else:
        page_prediction()


if __name__ == "__main__":
    main()
