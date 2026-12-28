# 🎬 Movie Genre Detector — Lab Edition (Style Latent)

Application web d'analyse multimodale d'affiches de films développée avec **Python**, **Streamlit** et l'**API Google Gemini**, habillée d'une interface sombre technique inspirée de **Latent (Awwwards)** (fond charbon `#0A0A0B`, typographie monospace, cadres fins `1px`, accents rouge-orange `#FF4D2A` et exemples d'affiches cliquables).

## Nouveautés de cette version

- **Design Cinéma-Tech sombre (Latent)** : thème natif `.streamlit/config.toml` + CSS sur mesure (`JetBrains Mono` & `Space Grotesk`), barre télémétrique système et cartes de résultats structurées.
- **3 affiches d'exemple intégrées (`samples/`)** : testables en 1 clic pendant la soutenance (*ORBIT 09*, *CHAMBRE 14*, *UN CAFÉ À DEUX*) sans avoir à chercher d'images.
- **Sorties structurées JSON (Pydantic)** : genre principal, genres secondaires, score de confiance (0–100 %), ambiance, indices visuels numérotés et justification en français.
- **Optimisation & Cache** : compression Pillow (`1024 px` max) + cache `@st.cache_data` par empreinte SHA-256 pour préserver le quota gratuit de l'API.
- **Boucle Human-in-the-Loop & Benchmark (`evaluate.py`)** : validation/correction enregistrée dans `feedback_log.csv` + script de mesure Top-1 / Top-3 Accuracy.

## Installation rapide

```bash
python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # Ajoutez votre clé GEMINI_API_KEY
streamlit run app.py
```

## Déploiement sur Streamlit Community Cloud

1. Poussez ce dossier sur GitHub (`.env` est ignoré automatiquement par `.gitignore`).
2. Déployez `app.py` sur [share.streamlit.io](https://share.streamlit.io).
3. Ajoutez dans **Settings → Secrets** :
   ```toml
   GEMINI_API_KEY = "votre_cle_api_gemini_ici"
   ```
