import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from kafka import KafkaConsumer, KafkaProducer
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from collecteur.collecteur import standardize_commande, validate_json  # noqa: E402

load_dotenv()

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:19092")
TOPIC = "orders"
DLQ_TOPIC = "orders.dlq"
MONGO_URI = os.getenv("MONGO_URI")

if not MONGO_URI:
    raise RuntimeError("MONGO_URI manquant dans le fichier .env (voir .env.example)")

DB_NAME = os.getenv("MONGO_DB", "multi_market")
collection = MongoClient(MONGO_URI)[DB_NAME]["commandes"]
collection.create_index("id_commande", unique=True)


def main():
    consumer = KafkaConsumer(
        TOPIC,
        group_id="mongo-writers",
        bootstrap_servers=BOOTSTRAP,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
    )
    dlq = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
    )
    print(f"🔄 Consommateur démarré — topic '{TOPIC}' -> MongoDB")
    try:
        for msg in consumer:
            data = msg.value
            canal = data.get("canal", "inconnu")
            valide, erreur = validate_json(data, canal)
            if valide:
                commande = standardize_commande(data, canal)
                collection.update_one(
                    {"id_commande": commande["id_commande"]},
                    {"$setOnInsert": commande},
                    upsert=True,
                )
                print(f"✅ Inséré: {commande['id_commande']} ({canal})")
            else:
                dlq.send(DLQ_TOPIC, value={"erreur": erreur, "payload": data})
                dlq.flush()
                print(f"⛔ Rejeté vers DLQ: {erreur}")
            consumer.commit()
    except KeyboardInterrupt:
        consumer.close()
        dlq.close()
        print("\n👋 Consommateur arrêté")


if __name__ == "__main__":
    main()
