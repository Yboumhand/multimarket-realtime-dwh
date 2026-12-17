# MultiMarket — Real-Time NoSQL Data Warehouse

## About

A real-time omnichannel order pipeline with Redpanda, MongoDB, MySQL KPI serving, and BI dashboards.

## Overview

Retail orders arrive in channel-specific schemas. This demo standardizes those events before operational monitoring and aggregate reporting.

## Architecture

```text
Channel simulators → Redpanda → validation/standardization → MongoDB
                                                               ├→ Streamlit dashboard
                                                               └→ 5-second KPI aggregation → MySQL → Power BI
```

Invalid events are routed to the `orders.dlq` topic. The producer also supports file-based input and archives processed files.

## Results

- Idempotent MongoDB writes use the order ID as a unique key.
- Invalid payloads are separated from the main order stream.
- MySQL exposes per-channel and total KPIs for BI; Streamlit reads live order data from MongoDB.

This is a development demo using synthetic data, not a measured production-latency benchmark.

## Quick start

Prerequisites: Python 3.10+, Docker Compose, and a MongoDB Atlas connection string.

1. Clone the repository and install dependencies: `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and set `MONGO_URI`.
3. Start Redpanda, its console, and MySQL with `docker compose up -d`.
4. In separate terminals, start `python consumer/consumer.py`, `python aggregator.py`, `python producer/producer.py`, then one or more channel simulators such as `python site_web.py`.
5. Optionally start the dashboard with `streamlit run main.py`.

The Redpanda Console is available at `http://localhost:8080`; the Streamlit dashboard is at `http://localhost:8501`.

## Limitations

The project uses synthetic order data, a single-node development broker, and periodic full-collection aggregation. Secrets and database credentials must be configured for local development; the sample MySQL credentials are development-only.

## Tech stack

Python · Redpanda/Kafka · MongoDB Atlas · MySQL 8 · Docker Compose · Streamlit · Plotly · Power BI

<details>
<summary>Original detailed guide</summary>

# MultiMarket — Real-Time Multi-Channel NoSQL Data Warehouse & BI Pipeline

An end-to-end streaming data pipeline and hybrid **NoSQL + SQL** analytics architecture that ingests heterogeneous retail orders from three sales channels (**Website**, **Mobile App**, and **Physical Stores**), validates and standardizes them in real time via **Redpanda (Kafka)**, stores them in **MongoDB Atlas**, serves aggregated KPIs in **MySQL 8.0** for **Power BI DirectQuery**, and provides a live operational dashboard in **Streamlit**.

---

## 1. Problem Statement

Modern omnichannel retail businesses generate order events across independent sales channels:
- **E-commerce Website** (requires shipping address and online payment details)
- **Mobile Application** (includes device metadata, app version, push notification flags, promo codes, and click-and-collect options)
- **Physical Stores** (includes store location and salesperson ID, with no shipping address)

Centralizing these heterogeneous, semi-structured JSON payloads into a traditional relational data warehouse poses three main challenges:
1. **Schema Variety**: Each channel emits different fields while sharing a core order structure.
2. **Real-Time Visibility**: Batch-only nightly ETL delays operational metrics such as revenue, cancellation rates, and top-selling products.
3. **BI Tool Compatibility**: Document stores (MongoDB) are ideal for flexible ingestion, whereas enterprise BI tools like **Power BI** work most seamlessly with relational SQL tables via DirectQuery.

---

## 2. Solution

**MultiMarket** solves this using a **hybrid Lambda-inspired streaming architecture**:
1. **Channel Simulators** generate realistic, channel-specific JSON orders using `Faker`.
2. **Kafka-Compatible Streaming (`Redpanda`)** decouples ingestion from processing:
   - A **Producer** watches source directories, publishes order events to the `orders` topic, and archives processed files.
   - A **Consumer** reads from `orders`, validates required common and channel-specific fields, standardizes the document schema, and performs idempotent upserts into **MongoDB Atlas** (with invalid payloads routed to a Dead-Letter Queue topic `orders.dlq`).
3. **NoSQL Data Warehouse (`MongoDB Atlas`)** stores the complete, schema-flexible `commandes` collection with a unique index on `id_commande`.
4. **SQL Serving Layer (`MySQL 8.0`)**: An **Aggregator** service runs MongoDB aggregation pipelines every 5 seconds and updates `kpis` and `top_produits` tables in MySQL for **Power BI DirectQuery**.
5. **Dual Visualization**:
   - **Streamlit + Plotly** (`main.py`) for real-time operational monitoring directly on MongoDB.
   - **Redpanda Console** (`localhost:8080`) for live Kafka topic, partition, and message inspection.
   - **Power BI Desktop** (via MySQL `market_kpi`) for executive KPI reporting.

---

## 3. System Design & Architecture

```mermaid
flowchart LR
    subgraph Sources["1. Data Generators (Python + Faker)"]
        WEB["site_web.py<br/>data/sources/site_web/"]
        MOB["application_mobile.py<br/>data/sources/application_mobile/"]
        BOU["boutique_physique.py<br/>data/sources/boutique_physique/"]
    end

    subgraph Streaming["2. Streaming Ingestion (Docker + Python)"]
        PROD["producer/producer.py"]
        RP["Redpanda Broker<br/>localhost:19092<br/>Topics: orders, orders.dlq"]
        CONS["consumer/consumer.py<br/>+ collecteur/collecteur.py<br/>(Validate & Standardize)"]
        UI_RP["Redpanda Console<br/>localhost:8080"]
    end

    subgraph Storage["3. Hybrid Storage & Serving"]
        MONGO[("MongoDB Atlas<br/>DB: multi_market<br/>Collection: commandes")]
        AGG["aggregator.py<br/>(5s Aggregation Loop)"]
        MYSQL[("MySQL 8.0 (Docker)<br/>localhost:3306<br/>DB: market_kpi<br/>Tables: kpis, top_produits")]
    end

    subgraph BI["4. Analytics & BI"]
        ST["Streamlit Dashboard<br/>main.py (localhost:8501)"]
        PBI["Power BI Desktop<br/>(DirectQuery)"]
    end

    WEB --> PROD
    MOB --> PROD
    BOU --> PROD
    PROD -->|"Publish JSON"| RP
    RP --- UI_RP
    RP -->|"Consume (group: mongo-writers)"| CONS
    CONS -->|"Invalid -> DLQ"| RP
    CONS -->|"Idempotent Upsert"| MONGO
    MONGO -->|"Aggregation Pipeline"| AGG
    AGG -->|"Upsert KPIs"| MYSQL
    MONGO -->|"Live Read"| ST
    MYSQL -->|"SQL DirectQuery"| PBI
```

### Component Breakdown

| Component | File / Service | Responsibility |
| :--- | :--- | :--- |
| **Channel Simulators** | `site_web.py`, `application_mobile.py`, `boutique_physique.py` | Generate up to 500 synthetic JSON orders per run (every 2–5s) with channel-specific schemas (`80%` confirmed, `20%` cancelled). |
| **Kafka Producer** | `producer/producer.py` | Polls `data/sources/*` every 1s, publishes JSON orders to Redpanda topic `orders` (keyed by `id_commande`), and moves files to `data/archive/`. |
| **Kafka Consumer** | `consumer/consumer.py` | Consumes `orders` (`group_id="mongo-writers"`), validates and standardizes payloads via `collecteur/collecteur.py`, upserts into MongoDB (`$setOnInsert`), and routes invalid records to `orders.dlq`. |
| **Direct Collector** *(Alternative)* | `collecteur/collecteur.py` | Standalone directory poller (10s interval) that can ingest JSON files directly into MongoDB without Kafka; also provides shared `validate_json` and `standardize_commande` functions. |
| **Message Broker & UI** | `docker-compose.yml` (`redpanda`, `console`) | Single-node Redpanda Kafka broker (`19092` external, `9092` internal) and Redpanda Console (`8080`). |
| **NoSQL Data Warehouse** | MongoDB Atlas | Stores unified order documents in `<MONGO_DB>.commandes` with a unique index on `id_commande`. |
| **KPI Aggregator** | `aggregator.py` | Runs MongoDB `$group` and `$unwind` pipelines every 5s to populate `kpis` (per channel + `TOTAL`) and `top_produits` (top 10 per channel) in MySQL. |
| **SQL Serving Layer** | `docker-compose.yml` (`mysql`), `db/init.sql` | MySQL 8.0 instance (`market_kpi` database, user `bi`) initialized with `kpis` and `top_produits` tables for Power BI DirectQuery. |
| **Operational Dashboard** | `main.py` | Streamlit + Plotly web app (`localhost:8501`) reading directly from MongoDB with 2s cache TTL. |

---

## 4. Technologies Used

- **Language**: Python 3.10+
- **Streaming**: Redpanda (`v24.2.4`), Redpanda Console, `kafka-python`
- **NoSQL Database**: MongoDB Atlas (`pymongo[srv]`)
- **Relational Serving Layer**: MySQL 8.0 (`mysql-connector-python`)
- **Containerization**: Docker & Docker Compose
- **Data Simulation & Processing**: `Faker`, `pandas`, `python-dotenv`
- **Visualization & BI**: `streamlit`, `plotly`, Power BI Desktop (DirectQuery)

---

## 5. Project Structure

```text
datawarehouse_nosql/
├── collecteur/
│   └── collecteur.py          # Validation, standardization & direct MongoDB poller
├── consumer/
│   └── consumer.py            # Kafka consumer -> MongoDB + DLQ (orders.dlq)
├── producer/
│   └── producer.py            # File watcher -> Redpanda producer (orders)
├── db/
│   └── init.sql               # MySQL schema (kpis, top_produits)
├── aggregator.py              # MongoDB -> MySQL 5s KPI aggregation job
├── main.py                    # Streamlit + Plotly real-time dashboard
├── site_web.py                # Website order simulator
├── application_mobile.py      # Mobile app order simulator
├── boutique_physique.py       # Physical store order simulator
├── docker-compose.yml         # Redpanda, Redpanda Console, MySQL 8.0
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variables template
└── .gitignore
```

---

## 6. How to Run Locally (Linux & Windows)

### Prerequisites

- **All Platforms**:
  - [Git](https://git-scm.com/)
  - [Python 3.10+](https://www.python.org/downloads/)
  - A free **MongoDB Atlas** M0 cluster (ensure your current public IP is allowed in **Atlas -> Network Access**).
- **Linux**:
  - [Docker Engine](https://docs.docker.com/engine/install/) + Docker Compose plugin (`docker compose version`)
- **Windows**:
  - [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/) (with **WSL 2** backend enabled and Docker Desktop running)
  - *(Optional for BI)* [Power BI Desktop](https://powerbi.microsoft.com/desktop/) + [MySQL Connector/NET](https://dev.mysql.com/downloads/connector/net/)

---

### Step 1: Clone the Repository

```bash
git clone <your-github-repo-url>
cd datawarehouse_nosql
```

---

### Step 2: Set Up Python Virtual Environment & Dependencies

**Linux (bash/zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, or use Command Prompt: `.venv\Scripts\activate.bat`.)*

---

### Step 3: Configure Environment Variables

**Linux:**
```bash
cp .env.example .env
```

**Windows (PowerShell / CMD):**
```powershell
copy .env.example .env
```

Edit `.env` and fill in your MongoDB Atlas connection string:
```ini
MONGO_URI=mongodb+srv://<USER>:<PASSWORD>@<CLUSTER>.mongodb.net/
MONGO_DB=multi_market

KAFKA_BOOTSTRAP=localhost:19092

MYSQL_HOST=localhost
MYSQL_USER=bi
MYSQL_PASSWORD=bi
```

---

### Step 4: Start Docker Infrastructure (Redpanda + Console + MySQL)

Works identically on **Linux** and **Windows (with Docker Desktop running)**:

```bash
docker compose up -d
```

Verify that all 3 containers (`redpanda`, `console`, `mysql`) are up:
```bash
docker compose ps
```

> **Note:** MySQL automatically runs `db/init.sql` on first startup to create the `market_kpi` database and the `kpis` and `top_produits` tables.

---

### Step 5: Start the Streaming Pipeline & Simulators

Open separate terminals (each with `.venv` activated) and run:

1. **Kafka Producer** (watches `data/sources/*` and publishes to Redpanda):
   ```bash
   python producer/producer.py
   ```
2. **Kafka Consumer** (validates, standardizes, writes to MongoDB, sends invalid events to `orders.dlq`):
   ```bash
   python consumer/consumer.py
   ```
3. **KPI Aggregator** (syncs MongoDB aggregations to MySQL every 5 seconds):
   ```bash
   python aggregator.py
   ```
4. **Order Simulators** (run one or all three in separate terminals):
   ```bash
   python site_web.py
   python application_mobile.py
   python boutique_physique.py
   ```
5. **Streamlit Dashboard**:
   ```bash
   streamlit run main.py
   ```

---

### Step 6: Access the Interfaces & Connect Power BI

| Interface | URL / Connection Details |
| :--- | :--- |
| **Streamlit Dashboard** | `http://localhost:8501` |
| **Redpanda Console** | `http://localhost:8080` (inspect `orders` and `orders.dlq` topics) |
| **MySQL (Power BI DirectQuery)** | Server: `localhost` \| Port: `3306` \| Database: `market_kpi` \| User: `bi` \| Password: `bi` |

#### Connecting Power BI Desktop (Windows)
1. Open **Power BI Desktop** -> **Get Data** -> **MySQL database**.
2. Enter Server `localhost:3306` and Database `market_kpi`.
3. Select **DirectQuery** mode (or Import) and authenticate with Database credentials (`bi` / `bi`).
4. Load the `kpis` and `top_produits` tables to build your live executive dashboard.

---

### Stopping the Stack

Press `Ctrl+C` in each Python terminal, then stop the Docker services:
```bash
docker compose down
```
*(Use `docker compose down -v` if you also want to reset Docker volumes and re-initialize MySQL from scratch.)*

---

## 7. Results

- **End-to-End Streaming**: Multi-channel orders flow from JSON generation through Redpanda to MongoDB Atlas in sub-second latency, with automatic archiving to `data/archive/`.
- **Data Quality & Idempotency**: Schema validation enforces required common and channel-specific fields, invalid payloads are isolated in `orders.dlq`, and MongoDB `$setOnInsert` + unique index on `id_commande` prevents duplicate orders.
- **Dual-Speed Analytics**: Operations teams monitor granular live orders in **Streamlit** (`main.py`), while **MySQL** (`kpis` and `top_produits`) stays synchronized every 5 seconds for **Power BI DirectQuery**.

---

## 8. Limitations & Future Improvements

- **File-Polling Ingestion**: `producer.py` polls local directories every 1s instead of receiving events via HTTP webhooks/REST APIs (e.g., FastAPI).
- **Synthetic Data Cap**: Each simulator stops after 500 generated orders (`compteur < 500`) using synthetic `Faker` data.
- **Full-Scan Aggregation**: `aggregator.py` re-computes aggregations across the full `commandes` collection every 5s and executes `DELETE FROM top_produits` + re-insert; at large scale, this should be replaced with incremental streaming aggregations (e.g., **MongoDB Change Streams**, **Kafka Streams**, or **Apache Flink**).
- **Development-Grade Infrastructure**: Redpanda runs in single-node `--mode dev-container` and `docker-compose.yml` uses static development credentials (`root`, `bi`) without TLS or SASL authentication.
- **No Automated Test Suite**: Validation and aggregation logic currently lack unit/integration tests (`pytest`).

</details>
