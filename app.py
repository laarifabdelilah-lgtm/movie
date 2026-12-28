import csv

import hashlib

import html

import io

import os

from datetime import datetime

from pathlib import Path

from typing import Literal, Optional

 

import streamlit as st

from dotenv import load_dotenv

from google import genai

from google.genai import types

from PIL import Image

from pydantic import BaseModel, Field

 

from i18n import LANG_OPTIONS, MODEL_PROFILES, SUPPORTED_LANGUAGES, genre_label, t

 

# Chargement des variables d'environnement locales (.env)

load_dotenv()

 

GENRES_LIST = [

    "Comédie",

    "Drame",

    "Action",

    "Romance",

    "Horreur",

    "Thriller",

    "Science-fiction",

    "Aventure",

    "Animation",

    "Documentaire",

]

 

GenreType = Literal[

    "Comédie",

    "Drame",

    "Action",

    "Romance",

    "Horreur",

    "Thriller",

    "Science-fiction",

    "Aventure",

    "Animation",

    "Documentaire",

]

 

AVAILABLE_MODELS = [

    "gemini-3.1-flash-lite",

    "gemini-3.5-flash-lite",

    "gemini-3.8-flash",

]

MAX_IMAGE_DIM = 1024

FEEDBACK_FILE = "feedback_log.csv"

SAMPLES_DIR = Path(__file__).parent / "samples"

 

SAMPLE_POSTERS = [

    {

        "id": "01",

        "title": "ORBIT 09",

        "tag": "SCI-FI / SPACE",

        "file": "orbit_09.jpg",

    },

    {

        "id": "02",

        "title": "CHAMBRE 14",

        "tag": "HORREUR / THRILLER",

        "file": "chambre_14.jpg",

    },

    {

        "id": "03",

        "title": "UN CAFÉ À DEUX",

        "tag": "COMÉDIE / ROMANCE",

        "file": "un_cafe_a_deux.jpg",

    },

]

 

class MovieGenreAnalysis(BaseModel):

    est_affiche_film: bool = Field(

        description=(

            "True uniquement si l'image est une affiche de film ou de série (réelle ou fictive) ; "

            "False si c'est une photo ordinaire, un selfie, un événement, un paysage, de la nourriture, "

            "un document, un produit ou une capture d'écran."

        )

    )

    raison_rejet: Optional[str] = Field(

        default=None,

        description=(

            "Si est_affiche_film est False, courte explication (1 à 2 phrases) dans la langue "

            "sélectionnée indiquant ce que montre réellement l'image et pourquoi ce n'est pas une "

            "affiche de film ; sinon null."

        ),

    )

    titre_detecte: Optional[str] = Field(

        default=None,

        description="Titre du film s'il est clairement lisible sur l'affiche, sinon null.",

    )

    genre_principal: GenreType = Field(

        description="Le genre cinématographique principal le plus probable."

    )

    genres_secondaires: list[GenreType] = Field(

        default_factory=list,

        description="0 à 3 genres secondaires éventuels, différents du genre principal.",

    )

    score_confiance: int = Field(

        ge=0,

        le=100,

        description="Estimation de confiance visuelle entre 0 et 100.",

    )

    ambiance: str = Field(

        description="Atmosphère générale de l'affiche en 2 à 5 mots (ex: Sombre et angoissante)."

    )

    indices_visuels: list[str] = Field(

        description="Liste de 3 à 5 indices visuels concrets (couleurs, typographie, personnages, décor, objets)."

    )

    justification: str = Field(

        description="Courte justification claire en français (2 à 3 phrases) expliquant le choix du genre."

    )

    avertissement: str = Field(

        description="Rappel bref précisant qu'il s'agit d'une estimation visuelle et non d'une certitude."

    )

 

def inject_latent_css(is_rtl: bool = False) -> None:

    """Injecte le système de design inspiré de Latent (Awwwards) : charbon, monospace, cadres 1px, accent rouge-orange."""

    arabic_font_import = (

        "@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap');\n"

        if is_rtl

        else ""

    )

    font_family_rule = (

        "'IBM Plex Sans Arabic', 'JetBrains Mono', monospace"

        if is_rtl

        else "'JetBrains Mono', monospace"

    )

    rtl_rules = (

        """

        .block-container,

        .lab-card,

        .lab-card-accent,

        .sample-meta,

        .sample-banner,

        .model-profile-box,

        .latent-section-label {

            direction: rtl;

            text-align: right;

        }

        .latent-hero {

            direction: rtl;

            text-align: right;

            border-left: none !important;

            border-right: 2px solid var(--accent) !important;

            padding-left: 0 !important;

            padding-right: 18px !important;

        }

        .ltr-tech,

        .lab-score-value,

        .cue-idx,

        .telemetry-strip strong {

            direction: ltr;

            unicode-bidi: embed;

            display: inline-block;

        }

        """

        if is_rtl

        else ""

    )

 

    st.markdown(

        f"""

        <style>

        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

        {arabic_font_import}

 

        :root {{

            --bg-canvas: #0A0A0B;

            --bg-surface: #111113;

            --bg-elevated: #16161A;

            --border-hairline: #232328;

            --border-strong: #34343C;

            --accent: #FF4D2A;

            --accent-dim: rgba(255, 77, 42, 0.14);

            --text-main: #F4F4F6;

            --text-muted: #8A8A93;

            --ok: #2EE59D;

        }}

 

        html, body, [data-testid="stAppViewContainer"] {{

            background-color: var(--bg-canvas) !important;

            color: var(--text-main) !important;

            font-family: {font_family_rule} !important;

        }}

 

        /* Masquer Deploy, menu et footer sans masquer le bouton sidebar */

        [data-testid="stDeployButton"],

        #MainMenu,

        footer {{

            display: none !important;

        }}

 

        [data-testid="stHeader"] {{

            background: rgba(10, 10, 11, 0.85) !important;

            border-bottom: 1px solid var(--border-hairline);

        }}

 

        [data-testid="stSidebar"] {{

            background-color: var(--bg-surface) !important;

            border-right: 1px solid var(--border-hairline) !important;

        }}

 

        .block-container {{

            padding-top: 4.5rem !important;

            padding-bottom: 3rem !important;

            max-width: 1220px !important;

        }}

 

        /* Barre supérieure façon laboratoire cinéma-tech */

        .latent-topbar {{

            display: flex;

            justify-content: space-between;

            align-items: center;

            flex-wrap: wrap;

            gap: 8px 14px;

            padding: 10px 14px;

            background: var(--bg-surface);

            border: 1px solid var(--border-hairline);

            margin-bottom: 24px;

            font-size: 12px;

            letter-spacing: 0.08em;

            text-transform: uppercase;

        }}

 

        .latent-brand {{

            color: var(--text-main);

            font-weight: 700;

        }}

 

        .latent-brand span {{

            color: var(--accent);

        }}

 

        .latent-status-group {{

            display: flex;

            align-items: center;

            flex-wrap: wrap;

            gap: 8px 16px;

            color: var(--text-muted);

        }}

 

        .status-dot-ok {{

            color: var(--ok);

            font-weight: 600;

        }}

 

        .status-dot-err {{

            color: var(--accent);

            font-weight: 600;

        }}

 

        /* Cartes d'exemples & profils */

        .sample-card {{

            border: 1px solid var(--border-hairline);

            background: var(--bg-surface);

            padding: 8px;

            transition: border-color 0.2s ease, background-color 0.2s ease;

            margin-bottom: 8px;

        }}

        .sample-card:hover {{

            border-color: var(--accent);

        }}

        .sample-card-active {{

            border-color: var(--accent);

            background: rgba(255, 77, 42, 0.06);

        }}

        .sample-banner {{

            border: 1px solid var(--border-hairline);

            border-left: 3px solid var(--accent);

            background: var(--bg-surface);

            padding: 8px 12px;

            font-size: 12px;

            color: var(--text-muted);

            margin-bottom: 12px;

        }}

        .model-profile-box {{

            border: 1px solid var(--border-hairline);

            background: var(--bg-elevated);

            padding: 8px 10px;

            font-size: 11px;

            color: var(--text-muted);

            margin-top: 6px;

            margin-bottom: 12px;

        }}

        .model-profile-kicker {{

            color: var(--accent);

            font-weight: 600;

            font-size: 10px;

            letter-spacing: 0.08em;

            margin-bottom: 3px;

        }}

 

        /* Titre éditorial technique */

        .latent-hero {{

            border-left: 2px solid var(--accent);

            padding-left: 18px;

            margin-bottom: 26px;

        }}

 

        {rtl_rules}

        """

        + """

        .latent-eyebrow {

            font-size: 11px;

            letter-spacing: 0.14em;

            color: var(--accent);

            text-transform: uppercase;

            margin-bottom: 6px;

        }

 

        .latent-title {

            font-family: 'Space Grotesk', sans-serif !important;

            font-size: 36px;

            font-weight: 700;

            letter-spacing: -0.02em;

            color: var(--text-main);

            line-height: 1.1;

            margin: 0 0 8px 0;

        }

 

        .latent-subtitle {

            font-size: 13px;

            color: var(--text-muted);

            max-width: 720px;

            line-height: 1.6;

            margin: 0;

        }

 

        /* Séparateur de section technique */

        .latent-section-label {

            font-size: 11px;

            letter-spacing: 0.14em;

            text-transform: uppercase;

            color: var(--text-muted);

            border-bottom: 1px solid var(--border-hairline);

            padding-bottom: 8px;

            margin: 22px 0 14px 0;

            display: flex;

            justify-content: space-between;

        }

 

        .latent-section-label span.accent {

            color: var(--accent);

        }

 

        /* Cartes d'exemples cliquables */

        .sample-meta {

            background: var(--bg-surface);

            border: 1px solid var(--border-hairline);

            border-top: none;

            padding: 8px 10px;

            margin-top: -12px;

            margin-bottom: 8px;

        }

 

        .sample-id {

            font-size: 10px;

            color: var(--accent);

            letter-spacing: 0.12em;

        }

 

        .sample-title {

            font-family: 'Space Grotesk', sans-serif;

            font-size: 14px;

            font-weight: 600;

            color: var(--text-main);

        }

 

        .sample-tag {

            font-size: 10px;

            color: var(--text-muted);

            letter-spacing: 0.08em;

        }

 

        /* Panneau télémétrie poster */

        .telemetry-strip {

            background: var(--bg-surface);

            border: 1px solid var(--border-hairline);

            padding: 10px 12px;

            font-size: 11px;

            color: var(--text-muted);

            display: grid;

            grid-template-columns: repeat(2, 1fr);

            gap: 6px 12px;

            margin-top: 8px;

        }

 

        .telemetry-strip strong {

            color: var(--text-main);

            font-weight: 500;

        }

 

        /* Cartes de résultats structurés */

        .lab-card {

            background: var(--bg-surface);

            border: 1px solid var(--border-hairline);

            padding: 16px 18px;

            margin-bottom: 12px;

        }

 

        .lab-card-accent {

            background: var(--bg-surface);

            border: 1px solid var(--accent);

            box-shadow: inset 0 0 0 1px rgba(255, 77, 42, 0.15);

            padding: 16px 18px;

            margin-bottom: 12px;

        }

 

        .lab-kicker {

            font-size: 10px;

            letter-spacing: 0.14em;

            text-transform: uppercase;

            color: var(--text-muted);

            margin-bottom: 6px;

        }

 

        .lab-primary-value {

            font-family: 'Space Grotesk', sans-serif;

            font-size: 30px;

            font-weight: 700;

            color: var(--text-main);

            line-height: 1.15;

        }

 

        .lab-score-value {

            font-family: 'JetBrains Mono', monospace;

            font-size: 28px;

            font-weight: 700;

            color: var(--accent);

            line-height: 1.15;

        }

 

        .conf-track {

            width: 100%;

            height: 6px;

            background: #1C1C21;

            border: 1px solid var(--border-hairline);

            margin-top: 10px;

            overflow: hidden;

        }

 

        .conf-fill {

            height: 100%;

            background: linear-gradient(90deg, #FF4D2A, #FF7A3D);

        }

 

        .tag-chip {

            display: inline-block;

            padding: 4px 10px;

            margin: 4px 6px 4px 0;

            font-size: 11px;

            letter-spacing: 0.08em;

            text-transform: uppercase;

            border: 1px solid var(--border-strong);

            background: var(--bg-elevated);

            color: var(--text-main);

        }

 

        .tag-chip-accent {

            border-color: var(--accent);

            background: var(--accent-dim);

            color: #FF8C73;

        }

 

        .cue-row {

            display: flex;

            gap: 10px;

            padding: 7px 0;

            border-bottom: 1px solid #1A1A1F;

            font-size: 12.5px;

            line-height: 1.5;

            color: var(--text-main);

        }

 

        .cue-row:last-child {

            border-bottom: none;

        }

 

        .cue-idx {

            color: var(--accent);

            font-weight: 600;

            min-width: 22px;

        }

 

        .rationale-text {

            font-family: 'Space Grotesk', sans-serif;

            font-size: 14.5px;

            line-height: 1.65;

            color: #E2E2E8;

            margin: 0;

        }

 

        .disclaimer-box {

            font-size: 11px;

            color: var(--text-muted);

            border-left: 2px solid var(--border-strong);

            padding-left: 10px;

            margin-top: 8px;

        }

 

        /* Boutons Streamlit sharp & techniques */

        .stButton > button {

            border-radius: 2px !important;

            border: 1px solid var(--border-strong) !important;

            background-color: var(--bg-elevated) !important;

            color: var(--text-main) !important;

            font-family: 'JetBrains Mono', monospace !important;

            font-size: 12px !important;

            letter-spacing: 0.08em !important;

            text-transform: uppercase !important;

            transition: border-color 0.15s ease, background-color 0.15s ease !important;

        }

 

        .stButton > button:hover {

            border-color: var(--accent) !important;

            color: #FFFFFF !important;

        }

 

        .stButton > button[kind="primary"] {

            background-color: var(--accent) !important;

            border-color: var(--accent) !important;

            color: #0A0A0B !important;

            font-weight: 700 !important;

        }

 

        .stButton > button[kind="primary"]:hover {

            background-color: #FF6242 !important;

            border-color: #FF6242 !important;

        }

 

        /* File uploader sombre avec bordure technique */

        [data-testid="stFileUploaderDropzone"] {

            background-color: var(--bg-surface) !important;

            border: 1px dashed var(--border-strong) !important;

            border-radius: 2px !important;

        }

 

        [data-testid="stFileUploaderDropzone"]:hover {

            border-color: var(--accent) !important;

        }

        </style>

        """,

        unsafe_allow_html=True,

    )

 

def get_api_key() -> Optional[str]:

    """Récupère la clé API depuis Streamlit Secrets (cloud) ou .env (local)."""

    try:

        key = st.secrets.get("GEMINI_API_KEY")

        if key:

            return key

    except Exception:

        pass

    return os.getenv("GEMINI_API_KEY")

 

def optimize_image(image: Image.Image) -> tuple[bytes, str]:

    """Redimensionne et compresse l'affiche pour réduire la latence et les tokens."""

    img = image.copy()

    if img.mode in ("RGBA", "P", "LA"):

        img = img.convert("RGB")

    img.thumbnail((MAX_IMAGE_DIM, MAX_IMAGE_DIM), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()

    img.save(buffer, format="JPEG", quality=85, optimize=True)

    return buffer.getvalue(), "image/jpeg"

 

@st.cache_data(show_spinner=False, ttl=3600)

def analyze_poster_cached(

    image_hash: str,

    image_bytes: bytes,

    mime_type: str,

    model_name: str,

    _api_key: str,

    lang: str = "fr",

    cache_version: str = "v2",

) -> dict:

    """Appelle l'API Gemini avec sortie structurée JSON et mise en cache par hash d'image et langue."""

    client = genai.Client(api_key=_api_key)

    image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

 

    lang_instruction = {

        "fr": "Réponds en français",

        "en": "Respond in English for raison_rejet, ambiance, indices_visuels, justification, and avertissement",

        "ar": "أجب باللغة العربية الفصحى الحديثة لحقول raison_rejet و ambiance و indices_visuels و justification و avertissement",

    }.get(lang, "Réponds en français")

 

    prompt = (

        "ÉTAPE 1 (GARDE-FOU OBLIGATOIRE) : Vérifie EN PREMIER si cette image est réellement une affiche "

        "de film ou de série (réelle ou fictive). Si ce n'est PAS une affiche de film (ex: photo ordinaire, "

        "selfie, événement, paysage, nourriture, document, produit, capture d'écran), tu dois IMPÉRATIVEMENT "

        "mettre `est_affiche_film = False`, `score_confiance = 0`, et remplir `raison_rejet` (1 à 2 phrases "

        "expliquant ce que montre réellement l'image et pourquoi ce n'est pas une affiche de film).\n"

        "ÉTAPE 2 : Si `est_affiche_film = True`, mets `raison_rejet = null` et analyse cette affiche de film "

        "en te basant uniquement sur ses indices visuels (palette de couleurs, typographie, posture des "

        "personnages, objets, décor et ambiance).\n"

        f"Choisis le genre principal et les genres secondaires éventuels strictement parmi : "

        f"{', '.join(GENRES_LIST)}.\n"

        f"{lang_instruction} en respectant strictement le schéma JSON demandé."

    )

 

    response = client.models.generate_content(

        model=model_name,

        contents=[prompt, image_part],

        config=types.GenerateContentConfig(

            response_mime_type="application/json",

            response_schema=MovieGenreAnalysis,

            temperature=0.2,

        ),

    )

 

    parsed = MovieGenreAnalysis.model_validate_json(response.text)

    return parsed.model_dump()

 

def save_feedback(

    filename: str,

    predicted_genre: str,

    is_correct: bool,

    corrected_genre: str,

    model_name: str,

) -> None:

    """Enregistre la validation ou correction utilisateur dans feedback_log.csv."""

    file_exists = os.path.isfile(FEEDBACK_FILE)

    with open(FEEDBACK_FILE, mode="a", newline="", encoding="utf-8") as f:

        writer = csv.writer(f)

        if not file_exists:

            writer.writerow(

                [

                    "timestamp",

                    "filename",

                    "model",

                    "predicted_genre",

                    "is_correct",

                    "corrected_genre",

                ]

            )

        writer.writerow(

            [

                datetime.now().isoformat(timespec="seconds"),

                filename,

                model_name,

                predicted_genre,

                is_correct,

                corrected_genre,

            ]

        )

 

def load_feedback_stats() -> tuple[int, float]:

    """Calcule le nombre total de retours et le taux de précision enregistré."""

    if not os.path.isfile(FEEDBACK_FILE):

        return 0, 0.0

    total = 0

    correct = 0

    with open(FEEDBACK_FILE, mode="r", encoding="utf-8") as f:

        reader = csv.DictReader(f)

        for row in reader:

            total += 1

            if row.get("is_correct") == "True":

                correct += 1

    accuracy = (correct / total * 100.0) if total > 0 else 0.0

    return total, accuracy

 

# --- Configuration de la page ---

current_lang = st.session_state.get("lang", "fr")

st.set_page_config(

    page_title=t(current_lang, "page_title"),

    page_icon="🎬",

    layout="wide",

)

 

if "lang" not in st.session_state:

    st.session_state.lang = "fr"

if "history" not in st.session_state:

    st.session_state.history = []

if "active_sample" not in st.session_state:

    st.session_state.active_sample = None

if "scroll_to_workspace" not in st.session_state:

    st.session_state.scroll_to_workspace = False

 

lang = st.session_state.lang

inject_latent_css(is_rtl=(lang == "ar"))

 

# --- Barre latérale technique ---

with st.sidebar:

    selected_lang = st.radio(

        t(lang, "lang_label"),

        options=SUPPORTED_LANGUAGES,

        index=SUPPORTED_LANGUAGES.index(lang),

        format_func=lambda code: LANG_OPTIONS[code],

        horizontal=True,

    )

    if selected_lang != lang:

        st.session_state.lang = selected_lang

        st.rerun()

 

    st.markdown(

        f'<div class="latent-eyebrow">{t(lang, "sidebar_eyebrow")}</div>',

        unsafe_allow_html=True,

    )

    selected_model = st.selectbox(

        t(lang, "model_label"),

        options=AVAILABLE_MODELS,

        index=0,

        help=t(lang, "model_help"),

    )

    model_desc = MODEL_PROFILES.get(lang, MODEL_PROFILES["fr"]).get(selected_model, "")

    st.markdown(

        f"""

        <div class="model-profile-box">

            <div class="model-profile-kicker">{t(lang, "model_profile_kicker")}</div>

            <div>{html.escape(model_desc)}</div>

        </div>

        """,

        unsafe_allow_html=True,

    )

 

    st.markdown(

        f'<div class="latent-section-label"><span>{t(lang, "telemetry_section")}</span></div>',

        unsafe_allow_html=True,

    )

    total_fb, acc_fb = load_feedback_stats()

    if total_fb > 0:

        st.metric(

            t(lang, "metric_accuracy"),

            f"{acc_fb:.1f} %",

            t(lang, "metric_tests", count=total_fb),

        )

    else:

        st.caption(t(lang, "no_feedback"))

 

    if st.session_state.history:

        st.markdown(

            f'<div class="latent-section-label"><span>{t(lang, "session_log")}</span></div>',

            unsafe_allow_html=True,

        )

        for item in reversed(st.session_state.history[-5:]):

            g_lbl = genre_label(lang, item["genre"])

            st.markdown(

                f"`{item['score']:02d}%` **{g_lbl}** · _{item['filename']}_"

            )

 

# --- Hero éditorial technique ---

st.markdown(

    f"""

    <div class="latent-hero">

        <div class="latent-eyebrow">{t(lang, "hero_eyebrow")}</div>

        <h1 class="latent-title">{t(lang, "hero_title")}</h1>

        <p class="latent-subtitle">{t(lang, "hero_subtitle")}</p>

    </div>

    """,

    unsafe_allow_html=True,

)

 

# --- Section 01 : Exemples cliquables façon Latent ---

st.markdown(

    f"""

    <div class="latent-section-label">

        <span>{t(lang, "sec_01_left")}</span>

        <span class="accent">{t(lang, "sec_01_right")}</span>

    </div>

    """,

    unsafe_allow_html=True,

)

 

sample_cols = st.columns(3, gap="medium")

for col, sample in zip(sample_cols, SAMPLE_POSTERS):

    sample_path = SAMPLES_DIR / sample["file"]

    is_selected = st.session_state.active_sample == sample["file"]

    card_cls = "sample-card sample-card-active" if is_selected else "sample-card"

    sample_tag_localized = t(lang, f"sample_tag_{sample['id']}")

    with col:

        st.markdown(f'<div class="{card_cls}">', unsafe_allow_html=True)

        if sample_path.exists():

            st.image(str(sample_path), use_container_width=True)

        st.markdown(

            f"""

            <div class="sample-meta">

                <div class="sample-id">{t(lang, "sample_label")} {sample['id']}</div>

                <div class="sample-title">{sample['title']}</div>

                <div class="sample-tag">{sample_tag_localized}</div>

            </div>

            </div>

            """,

            unsafe_allow_html=True,

        )

        btn_label = (

            t(lang, "btn_active", id=sample["id"])

            if is_selected

            else t(lang, "btn_load", id=sample["id"])

        )

        if st.button(btn_label, key=f"load_sample_{sample['id']}", use_container_width=True):

            st.session_state.active_sample = sample["file"]

            st.session_state.scroll_to_workspace = True

            st.rerun()

 

# --- Section 02 : Upload personnel ---

st.markdown(

    f"""

    <div class="latent-section-label">

        <span>{t(lang, "sec_02_left")}</span>

        <span>{t(lang, "sec_02_right")}</span>

    </div>

    """,

    unsafe_allow_html=True,

)

 

uploaded_file = st.file_uploader(

    t(lang, "uploader_label"),

    type=["jpg", "jpeg", "png"],

    label_visibility="collapsed",

)

 

# Détermination de la source active (upload prioritaire sur l'exemple)

active_bytes: Optional[bytes] = None

active_name: Optional[str] = None

active_source_label: str = ""

is_sample_source: bool = False

 

if uploaded_file is not None:

    active_bytes = uploaded_file.getvalue()

    active_name = uploaded_file.name

    active_source_label = t(lang, "src_upload")

elif st.session_state.active_sample:

    sp = SAMPLES_DIR / st.session_state.active_sample

    if sp.exists():

        active_bytes = sp.read_bytes()

        active_name = sp.name

        active_source_label = t(lang, "src_sample")

        is_sample_source = True

 

# --- Section 03 : Workspace d'analyse ---

if active_bytes and active_name:

    try:

        image = Image.open(io.BytesIO(active_bytes))

    except Exception:

        st.error(t(lang, "img_decode_error"))

        st.stop()

 

    img_hash = hashlib.sha256(active_bytes).hexdigest()

    result_key = f"result_{img_hash}_{selected_model}_{lang}_v2"

 

    if is_sample_source:

        st.markdown(

            f'<div class="sample-banner">{t(lang, "sample_banner", name=html.escape(active_name))}</div>',

            unsafe_allow_html=True,

        )

 

    st.markdown(

        f"""

        <div id="workspace-analyse-visuelle" class="latent-section-label">

            <span>{t(lang, "sec_03_left")}</span>

            <span class="accent">{t(lang, "sec_03_right")}</span>

        </div>

        """,

        unsafe_allow_html=True,

    )

 

    # Redirection fluide vers le workspace après sélection d'un exemple

    if st.session_state.get("scroll_to_workspace"):

        st.session_state.scroll_to_workspace = False

        st.components.v1.html(

            """

            <script>

            (function() {

                const targetId = "workspace-analyse-visuelle";

                let attempts = 0;

                const maxAttempts = 15;

 

                function scrollToWorkspace() {

                    const el = window.parent.document.getElementById(targetId);

                    if (el) {

                        el.scrollIntoView({ behavior: "smooth", block: "start" });

                        return;

                    }

                    attempts += 1;

                    if (attempts < maxAttempts) {

                        setTimeout(scrollToWorkspace, 50);

                    }

                }

 

                window.requestAnimationFrame(scrollToWorkspace);

            })();

            </script>

            """,

            height=0,

        )

 

    col_left, col_right = st.columns([1, 1.35], gap="large")

 

    with col_left:

        st.image(image, use_container_width=True)

        st.markdown(

            f"""

            <div class="telemetry-strip">

                <div>{t(lang, "tel_src")}: <strong>{active_source_label}</strong></div>

                <div>{t(lang, "tel_file")}: <strong>{html.escape(active_name)}</strong></div>

                <div>{t(lang, "tel_res")}: <strong>{image.width}×{image.height} PX</strong></div>

                <div>{t(lang, "tel_size")}: <strong>{len(active_bytes) / 1024:.1f} KO</strong></div>

                <div>{t(lang, "tel_fmt")}: <strong>{image.format or 'JPEG'}</strong></div>

                <div>{t(lang, "tel_sha")}: <strong>{img_hash[:10]}…</strong></div>

            </div>

            """,

            unsafe_allow_html=True,

        )

 

    with col_right:

        run_clicked = st.button(

            t(lang, "btn_run"),

            type="primary",

            use_container_width=True,

        )

 

        if run_clicked:

            api_key = get_api_key()

            if not api_key:

                st.error(t(lang, "err_no_key"))

            else:

                try:

                    with st.spinner(t(lang, "spinner_text")):

                        opt_bytes, opt_mime = optimize_image(image)

                        result = analyze_poster_cached(

                            image_hash=img_hash,

                            image_bytes=opt_bytes,

                            mime_type=opt_mime,

                            model_name=selected_model,

                            _api_key=api_key,

                            lang=lang,

                        )

                    st.session_state[result_key] = result

                    st.session_state.history.append(

                        {

                            "filename": active_name,

                            "genre": result["genre_principal"],

                            "score": result["score_confiance"],

                        }

                    )

                except Exception as e:

                    err_msg = str(e)

                    if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:

                        st.error(t(lang, "err_429"))

                    elif "404" in err_msg or "NOT_FOUND" in err_msg:

                        st.error(t(lang, "err_404", model=selected_model))

                    else:

                        st.error(t(lang, "err_generic"))

                        st.caption(err_msg)

 

        if result_key in st.session_state:

            res = st.session_state[result_key]

            if not res.get("est_affiche_film", True):

                reject_texts = {

                    "fr": (

                        "IMAGE HORS SUJET — PAS UNE AFFICHE DE FILM",

                        "Veuillez importer une véritable affiche de film ou tester l'une des 3 affiches d'exemple ci-dessus.",

                    ),

                    "en": (

                        "NOT A MOVIE POSTER",

                        "Please upload an actual movie poster or try one of the 3 sample posters above.",

                    ),

                    "ar": (

                        "الصورة ليست ملصق فيلم",

                        "يرجى رفع ملصق فيلم حقيقي أو تجربة أحد الملصقات النموذجية الثلاثة أعلاه.",

                    ),

                }

                reject_title, reject_hint = reject_texts.get(lang, reject_texts["fr"])

                reject_reason = res.get("raison_rejet") or ""

                st.markdown(

                    f"""

                    <div class="lab-card" style="border: 1px solid #FF4D00; background: #141112;">

                        <div class="lab-kicker" style="color: #FF4D00;">00 // {reject_title}</div>

                        <p class="rationale-text" style="margin-top: 8px; color: #F4F4F6;">

                            {html.escape(reject_reason)}

                        </p>

                        <div class="disclaimer-box" style="margin-top: 10px; color: #8A8A93;">

                            {html.escape(reject_hint)}

                        </div>

                    </div>

                    """,

                    unsafe_allow_html=True,

                )

            else:

                conf = min(max(int(res["score_confiance"]), 0), 100)

                primary_genre_display = genre_label(lang, res["genre_principal"])

 

                k1, k2 = st.columns([1.2, 1], gap="small")

                with k1:

                    titre_line = (

                        f'<div style="font-size:11px;color:#8A8A93;margin-top:6px;">{t(lang, "detected_title")} : '

                        f'<span style="color:#F4F4F6;">{html.escape(res["titre_detecte"])}</span></div>'

                        if res.get("titre_detecte")

                        else ""

                    )

                    st.markdown(

                        f"""

                        <div class="lab-card-accent">

                            <div class="lab-kicker">{t(lang, "card_01_kicker")}</div>

                            <div class="lab-primary-value">{html.escape(primary_genre_display)}</div>

                            {titre_line}

                        </div>

                        """,

                        unsafe_allow_html=True,

                    )

                with k2:

                    st.markdown(

                        f"""

                        <div class="lab-card">

                            <div class="lab-kicker">{t(lang, "card_02_kicker")}</div>

                            <div class="lab-score-value">{conf}%</div>

                            <div class="conf-track">

                                <div class="conf-fill" style="width:{conf}%;"></div>

                            </div>

                        </div>

                        """,

                        unsafe_allow_html=True,

                    )

 

                secondaires = [

                    g for g in res.get("genres_secondaires", []) if g != res["genre_principal"]

                ]

                sec_chips = (

                    "".join(

                        f'<span class="tag-chip">{html.escape(genre_label(lang, g))}</span>'

                        for g in secondaires

                    )

                    if secondaires

                    else f'<span style="font-size:12px;color:#8A8A93;">{t(lang, "no_secondary")}</span>'

                )

 

                st.markdown(

                    f"""

                    <div class="lab-card">

                        <div class="lab-kicker">{t(lang, "card_03_kicker")}</div>

                        <div>

                            <span class="tag-chip tag-chip-accent">{html.escape(res["ambiance"])}</span>

                            {sec_chips}

                        </div>

                    </div>

                    """,

                    unsafe_allow_html=True,

                )

 

                cues_html = "".join(

                    f'<div class="cue-row"><span class="cue-idx">{i:02d}</span><span>{html.escape(c)}</span></div>'

                    for i, c in enumerate(res.get("indices_visuels", []), start=1)

                )

                st.markdown(

                    f"""

                    <div class="lab-card">

                        <div class="lab-kicker">{t(lang, "card_04_kicker")}</div>

                        {cues_html}

                    </div>

                    """,

                    unsafe_allow_html=True,

                )

 

                st.markdown(

                    f"""

                    <div class="lab-card">

                        <div class="lab-kicker">{t(lang, "card_05_kicker")}</div>

                        <p class="rationale-text">{html.escape(res["justification"])}</p>

                        <div class="disclaimer-box">{t(lang, "note_prefix")} : {html.escape(res["avertissement"])}</div>

                    </div>

                    """,

                    unsafe_allow_html=True,

                )

 

                with st.expander(t(lang, "hitl_expander")):

                    fb1, fb2 = st.columns(2)

                    with fb1:

                        if st.button(t(lang, "btn_validate"), key=f"ok_{img_hash}", use_container_width=True):

                            save_feedback(

                                active_name,

                                res["genre_principal"],

                                True,

                                res["genre_principal"],

                                selected_model,

                            )

                            st.success(t(lang, "validate_success"))

                    with fb2:

                        true_genre = st.selectbox(

                            t(lang, "true_genre_label"),

                            options=GENRES_LIST,

                            index=GENRES_LIST.index(res["genre_principal"]),

                            format_func=lambda g: genre_label(lang, g),

                            key=f"fix_sel_{img_hash}",

                        )

                        if st.button(t(lang, "btn_correct"), key=f"fix_btn_{img_hash}", use_container_width=True):

                            save_feedback(

                                active_name,

                                res["genre_principal"],

                                true_genre == res["genre_principal"],

                                true_genre,

                                selected_model,

                            )

                            st.success(t(lang, "correct_success", genre=genre_label(lang, true_genre)))

        else:

            st.markdown(

                f"""

                <div class="lab-card" style="border-style:dashed;">

                    <div class="lab-kicker">STATUS // STANDBY</div>

                    <p class="rationale-text" style="color:#8A8A93;">

                        {t(lang, "awaiting_inference")}

                    </p>

                </div>

                """,

                unsafe_allow_html=True,

            )

 

 