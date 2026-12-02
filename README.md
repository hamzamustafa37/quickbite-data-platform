# QuickBite — End-to-End Data Engineering Platform

## 1. Project Overview

QuickBite is a food-ordering data engineering project built to demonstrate **batch processing, event-driven ingestion, data transformation, incremental loading, orchestration, monitoring, and business intelligence** using Microsoft Fabric.

The platform processes order data from a Python FastAPI application, stores operational records in SQLite, and ingests data into a Microsoft Fabric Lakehouse.

The data follows a **Medallion Architecture (Bronze → Silver → Gold)** and supports sales reporting through Power BI.

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| Backend API | Python, FastAPI |
| Operational Database | SQLite, SQLAlchemy |
| Batch Ingestion | Microsoft Fabric Data Pipeline, REST Connector |
| Real-Time Ingestion | Fabric Eventstream, Azure Event Hubs SDK |
| Storage | Microsoft Fabric Lakehouse, OneLake |
| Data Processing | PySpark, Fabric Notebooks |
| Table Format | Delta Lake |
| Incremental Loading | Delta MERGE |
| Orchestration | Fabric Pipelines, Notebook Scheduling |
| Monitoring | Fabric Capacity Metrics, Failure Notifications |
| Reporting | Power BI |

## 3. System Architecture

### Batch Processing

```text
SQLite Database
       |
       v
FastAPI GET /orders
       |
       v
Fabric Data Pipeline
       |
       v
ForEach: 10 Batches
       |
       v
Bronze Files (JSON)
       |
       v
Fabric PySpark Notebook
       |
       v
Silver Delta Table
       |
       v
Gold Daily Sales Table
```

### Event-Driven Processing

```text
POST /orders
       |
       v
FastAPI
       |
       v
SQLite Database
       |
       v
Azure Event Hubs SDK
       |
       v
Microsoft Fabric Eventstream
       |
       v
bronze_live_orders
       |
       v
Scheduled Fabric Notebook
       |
       v
silver_live_orders
       |
       v
gold_live_sales
       |
       v
Power BI Sales Dashboard
```

The Eventstream writes orders into Bronze as events arrive. Silver and Gold are refreshed by scheduled notebook execution, currently configured for every 15 minutes.

## 4. Batch Ingestion

The batch ingestion pipeline retrieves order data from a REST API exposed by FastAPI.

**Pipeline:** `pl_quickbite_orders_ingestion`

Implementation:

- Extracts 5,000 test orders in 10 batches of 500 records.
- Uses a ForEach activity for paginated ingestion.
- Stores API responses as JSON files in the Bronze layer.
- Triggers a Fabric Notebook after successful ingestion.
- Validates records and builds Silver and Gold Delta tables.

The pipeline supports retries and has been tested with simulated failures and manual recovery.

## 5. Real-Time Ingestion

**Eventstream:** `es_quickbite_orders`

New orders are submitted using:

`POST /orders`

The API first stores the order in SQLite, then publishes an `order_created` event using the Azure Event Hubs Python SDK.

Fabric Eventstream receives the event and writes it to:

`dbo.bronze_live_orders`

### Verified Test

| Order ID | Revenue | Result |
|---|---:|---|
| 900008 | 31.00 | Published |
| 900009 | 40.00 | Published |
| 900010 | 50.00 | Published |

All three orders were observed in the Bronze table.

## 6. Medallion Architecture

### Bronze — Raw Ingestion

Stores incoming order data from batch and event-driven sources.

### Silver — Cleaned Data

PySpark transformations:

- Convert columns into appropriate data types.
- Validate required fields.
- Remove duplicate order IDs during processing.
- Reject invalid quantities and amounts.
- Use Delta MERGE to insert previously unseen orders.

**Real-time Silver table:** `silver_live_orders`

### Gold — Business Aggregations

Creates daily sales metrics using validated Silver data.

**Real-time Gold table:** `gold_live_sales`

Metrics include:

- Sales date
- Total number of orders
- Total revenue

The current Gold notebook rebuilds daily aggregates from Silver data. Incremental Gold optimization remains future work.

## 7. Automation and Monitoring

The real-time transformation notebook is:

`nb_quickbite_live_orders_transform`

It is configured with:

- An active 15-minute recurring schedule.
- Failure email notifications.
- Delta MERGE for Silver processing.
- Gold sales aggregation.

Fabric Capacity Metrics was also configured to monitor processing consumption, operations, and capacity utilization.

## 8. Power BI Reporting

A Power BI report was developed using the `gold_live_sales` semantic model.

Implemented visuals:

- Total Revenue KPI
- Total Orders KPI
- Daily Sales Trend

### Verified Sample Results

| Metric | Value |
|---|---:|
| Total Orders | 3 |
| Total Revenue | 121.00 |

These values are from the synthetic test dataset, not production sales.

## 9. Testing and Validation

Completed testing includes:

- FastAPI GET endpoint testing.
- FastAPI POST endpoint testing.
- SQLite order persistence.
- Batch ingestion of 5,000 records.
- Batch-level failure simulation and manual recovery.
- Event publication into Fabric Eventstream.
- Bronze Lakehouse ingestion verification.
- Silver Delta MERGE validation.
- Gold sales aggregation validation.
- Power BI reporting verification.

## 10. Security and Configuration

Eventstream connection strings are loaded through environment variables or a local `.env` file.

**Never commit credentials to GitHub.**

The `.gitignore` file should exclude:

```gitignore
.env
.venv/
__pycache__/
*.pyc
```

The temporary Cloudflare tunnel used for development exposes a local API to Fabric. Only synthetic test data should be shared through this temporary endpoint.

## 11. Known Limitations and Future Improvements

The project demonstrates a working end-to-end data engineering flow but is not yet production-ready.

Planned improvements:

- Transactional Outbox Pattern to avoid missing events after database commits.
- Reliable event publishing retries and recovery.
- Incremental Gold processing.
- Fully verified unattended scheduled processing.
- Additional data quality checks and operational alerts.
- More Power BI visualizations.
- Automated deployment and configuration management.

## 12. Project Outcome

QuickBite demonstrates how a Python-based operational application can integrate with Microsoft Fabric to support both batch ingestion and event-driven data processing.

It combines REST APIs, SQLite, Microsoft Fabric Pipelines, Eventstream, PySpark, Delta Lake, scheduled notebook processing, and Power BI into a practical end-to-end data engineering project.