"""Script d'évaluation quantitative (Benchmark) pour Movie Genre Detector.

Structure attendue du dossier dataset :
    dataset/
      Action/
        film1.jpg
      Horreur/
        film2.png
      ...

Exécution :
    python evaluate.py --dataset ./dataset --model gemini-3.1-flash-lite
"""

import argparse
import csv
import io
import os
import time
from collections import Counter
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field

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


class EvalPrediction(BaseModel):
    genre_principal: GenreType = Field(description="Genre principal prédit.")
    genres_secondaires: list[GenreType] = Field(
        default_factory=list, description="Jusqu'à 2 genres secondaires."
    )
    score_confiance: int = Field(ge=0, le=100)


def load_optimized_bytes(image_path: Path) -> bytes:
    img = Image.open(image_path)
    if img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")
    img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Movie Genre Detector")
    parser.add_argument("--dataset", required=True, help="Dossier contenant les sous-dossiers par genre")
    parser.add_argument("--model", default="gemini-3.1-flash-lite", help="Nom du modèle Gemini")
    parser.add_argument("--delay", type=float, default=6.5, help="Pause (secondes) pour respecter le Free Tier")
    parser.add_argument("--output", default="evaluation_results.csv", help="Fichier CSV de sortie")
    args = parser.parse_args()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Erreur : GEMINI_API_KEY introuvable dans .env")

    client = genai.Client(api_key=api_key)
    dataset_dir = Path(args.dataset)

    samples: list[tuple[Path, str]] = []
    for genre_dir in sorted(dataset_dir.iterdir()):
        if genre_dir.is_dir() and genre_dir.name in GENRES_LIST:
            for img_path in sorted(genre_dir.iterdir()):
                if img_path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                    samples.append((img_path, genre_dir.name))

    if not samples:
        raise SystemExit(
            f"Aucune image trouvée dans {dataset_dir}. "
            f"Sous-dossiers attendus : {', '.join(GENRES_LIST)}"
        )

    top1_correct = 0
    top3_correct = 0
    confusions: Counter[tuple[str, str]] = Counter()
    rows = []

    prompt = (
        f"Classe cette affiche de film parmi : {', '.join(GENRES_LIST)}. "
        "Retourne le genre principal, jusqu'à 2 genres secondaires et un score de confiance."
    )

    for idx, (img_path, true_genre) in enumerate(samples, start=1):
        img_bytes = load_optimized_bytes(img_path)
        image_part = types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg")

        response = client.models.generate_content(
            model=args.model,
            contents=[prompt, image_part],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EvalPrediction,
                temperature=0.0,
            ),
        )
        pred = EvalPrediction.model_validate_json(response.text)

        top3 = [pred.genre_principal] + [
            g for g in pred.genres_secondaires if g != pred.genre_principal
        ][:2]

        is_top1 = pred.genre_principal == true_genre
        is_top3 = true_genre in top3
        top1_correct += int(is_top1)
        top3_correct += int(is_top3)
        confusions[(true_genre, pred.genre_principal)] += 1

        rows.append(
            {
                "image": img_path.name,
                "true_genre": true_genre,
                "predicted_top1": pred.genre_principal,
                "predicted_top3": " | ".join(top3),
                "confidence": pred.score_confiance,
                "top1_match": is_top1,
                "top3_match": is_top3,
            }
        )
        print(
            f"[{idx}/{len(samples)}] {img_path.name} | Réel: {true_genre} -> "
            f"Prédit: {pred.genre_principal} ({'OK' if is_top1 else 'ERR'})"
        )
        if idx < len(samples):
            time.sleep(args.delay)

    with open(args.output, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    total = len(samples)
    print("\n=== Résumé du Benchmark ===")
    print(f"Total affiches testées : {total}")
    print(f"Top-1 Accuracy         : {top1_correct / total * 100:.1f} % ({top1_correct}/{total})")
    print(f"Top-3 Accuracy         : {top3_correct / total * 100:.1f} % ({top3_correct}/{total})")
    print(f"Résultats sauvegardés  : {args.output}")
    print("\nPrincipales confusions (Réel -> Prédit) :")
    for (t_g, p_g), count in confusions.most_common(10):
        if t_g != p_g:
            print(f"  - {t_g} -> {p_g} : {count}")


if __name__ == "__main__":
    main()
