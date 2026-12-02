import json
import os
import shutil
import time
from pathlib import Path

from dotenv import load_dotenv
from kafka import KafkaProducer

load_dotenv()

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:19092")
TOPIC = "orders"
SOURCES = [Path("data/sources") / c for c in ("site_web", "application_mobile", "boutique_physique")]
ARCHIVE = Path("data/archive")


def read_json(filepath, retries=3):
    for _ in range(retries):
        try:
            with open(filepath, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            time.sleep(0.2)
    return None


def main():
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
    )
    print(f"📤 Producteur démarré -> {BOOTSTRAP} (topic '{TOPIC}')")
    try:
        while True:
            for source in SOURCES:
                if not source.exists():
                    continue
                for filepath in sorted(source.glob("*.json")):
                    data = read_json(filepath)
                    if data is None:
                        print(f"⚠️  Fichier illisible (écriture en cours ?): {filepath.name}")
                        continue
                    producer.send(TOPIC, key=data.get("id_commande", filepath.stem), value=data)
                    producer.flush()
                    shutil.move(str(filepath), ARCHIVE / filepath.name)
                    print(f"📤 Publié: {data.get('id_commande')} ({source.name})")
            time.sleep(1)
    except KeyboardInterrupt:
        producer.close()
        print("\n👋 Producteur arrêté")


if __name__ == "__main__":
    main()
