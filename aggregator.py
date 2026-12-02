import os
import time
from datetime import datetime

import mysql.connector
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError("MONGO_URI manquant dans le fichier .env (voir .env.example)")

mongo_collection = MongoClient(MONGO_URI)[os.getenv("MONGO_DB", "multi_market")]["commandes"]

UPSERT_KPI = """
INSERT INTO kpis (canal, nb_commandes, ca_total, ca_moyen, annulees, taux_annulation)
VALUES (%s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    nb_commandes = VALUES(nb_commandes),
    ca_total = VALUES(ca_total),
    ca_moyen = VALUES(ca_moyen),
    annulees = VALUES(annulees),
    taux_annulation = VALUES(taux_annulation)
"""


def mysql_conn():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "bi"),
        password=os.getenv("MYSQL_PASSWORD", "bi"),
        database="market_kpi",
    )


def compute_kpis():
    pipeline = [
        {
            "$group": {
                "_id": "$canal",
                "nb": {"$sum": 1},
                "ca": {"$sum": {"$cond": [{"$eq": ["$statut", "annulée"]}, 0, "$montant_total"]}},
                "annulees": {"$sum": {"$cond": [{"$eq": ["$statut", "annulée"]}, 1, 0]}},
            }
        }
    ]
    rows = list(mongo_collection.aggregate(pipeline))
    rows.append(
        {
            "_id": "TOTAL",
            "nb": sum(r["nb"] for r in rows),
            "ca": sum(r["ca"] for r in rows),
            "annulees": sum(r["annulees"] for r in rows),
        }
    )
    return rows


def compute_top_produits(limit=10):
    pipeline = [
        {"$match": {"statut": {"$ne": "annulée"}}},
        {"$unwind": "$produits"},
        {
            "$group": {
                "_id": {"canal": "$canal", "produit": "$produits.nom_produit"},
                "quantite": {"$sum": "$produits.quantite"},
                "ca": {"$sum": "$produits.prix_total"},
            }
        },
    ]
    par_canal = {}
    for row in mongo_collection.aggregate(pipeline):
        par_canal.setdefault(row["_id"]["canal"], []).append(row)
    top = []
    for canal, items in par_canal.items():
        items.sort(key=lambda r: r["quantite"], reverse=True)
        for r in items[:limit]:
            top.append((canal, r["_id"]["produit"], r["quantite"], round(r["ca"], 2)))
    return top


def refresh(conn):
    cursor = conn.cursor()
    for r in compute_kpis():
        nb, ann = r["nb"], r["annulees"]
        confirmees = nb - ann
        ca_moyen = round(r["ca"] / confirmees, 2) if confirmees else 0
        taux = round(ann / nb * 100, 2) if nb else 0
        cursor.execute(
            UPSERT_KPI,
            (r["_id"], nb, round(r["ca"], 2), ca_moyen, ann, taux),
        )
    cursor.execute("DELETE FROM top_produits")
    for row in compute_top_produits():
        cursor.execute(
            "INSERT INTO top_produits (canal, produit, quantite, ca) VALUES (%s, %s, %s, %s)",
            row,
        )
    conn.commit()
    cursor.close()


def main():
    print("📊 Agrégateur démarré — refresh MySQL toutes les 5s")
    while True:
        try:
            conn = mysql_conn()
            refresh(conn)
            conn.close()
            print(f"[{datetime.now():%H:%M:%S}] ✅ KPIs mis à jour")
        except Exception as e:
            print(f"⚠️  Erreur (MySQL prête ?): {e}")
        time.sleep(5)


if __name__ == "__main__":
    main()
