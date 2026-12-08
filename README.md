<p align="center">
  <img src="assets/hero.svg" alt="Sunil Kumar Thadapaneni, Software Engineer: integration, backend and data. Enterprise integrations with Camel, webMethods and Kafka; REST APIs that retry safely and never lose data; data pipelines from Airbyte to dbt to Snowflake; test automation with Playwright and Maestro." width="100%" />
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"><img src="assets/connect.svg" alt="Connect on LinkedIn" height="46" /></a>
</p>

### 👋 About me

**I connect business systems so that orders and data move between them reliably**: integration first, with backend services and data pipelines around it.

- 💼 **Software Engineer at Vkraft Software Services** (2 years): production integrations with Apache Camel, webMethods and Kafka, including migrating 15+ webMethods interfaces to Camel
- 🧱 **Outside work** I build the same patterns end to end: event-driven order services, an ELT pipeline into Snowflake, and an LLM code-review agent
- 🧪 **I test what I build**: my main projects ship with automated tests that run in CI
- 🎯 **Open to** Software Engineer, Backend, Integration, Test Automation and Cloud Integration roles

### 📌 Proof in numbers

<p align="center">
  <img src="assets/highlights.svg" alt="Proof in numbers: 15+ interfaces migrated from webMethods to Apache Camel in production; 180+ automated tests (pytest, Playwright, Maestro, JUnit); 31 data-quality checks (dbt tests on every pipeline build); 10 integration POCs (REST, Kafka, AWS, Docker)." width="100%" />
</p>

### 🚀 Selected projects

<p align="center">
  <img src="assets/projects.svg" alt="Selected projects: Order integration (Spring Boot, Camel, Kafka, FastAPI); AI code-review agent (Python, Claude API, GitHub Actions); MySQL to Snowflake pipeline (Airbyte, dbt, 31 data-quality checks); Integration and test-automation POCs (10 POCs); Start-up SaaS designs (5 system designs); GrabSlot multi-tenant court booking (TypeScript, Next.js, Prisma)." width="100%" />
</p>

<details>
<summary><b>Project deep-dives</b>: the problem, what I built, and how it is proven</summary>
<br>

**Order integration hub** · `Java 21` `Spring Boot` `Apache Camel` `Kafka`
- **Problem:** Kafka delivers messages at least once and downstream systems fail, yet no order may be duplicated or lost.
- **Built:** REST intake → Kafka → a Camel route with an idempotent consumer, content enricher, content-based router, a wire tap for high-value review, and a dead-letter topic that keeps the original payload for replay. The same flow is rebuilt in Python (FastAPI, Kafka, SQLite) with retries and a DLQ.
- **Proof:** JUnit tests run in CI on every change; the Python version has its own pytest suite.

**AI code-review agent** · `Python` `Claude API` `Pydantic` `GitHub Actions`
- **Problem:** chat-style AI reviewers return free text and comment on lines that are not in the diff, so GitHub rejects the review.
- **Built:** typed, schema-checked output; every finding is checked against the lines that actually changed; PR text is handled as data to resist prompt injection; one review per PR with inline comments, as a CLI or a GitHub Action.
- **Proof:** tests run in CI.

**MySQL → Snowflake pipeline** · `Airbyte` `dbt` `Snowflake` `MySQL`
- **Problem:** analytics needs a clean, de-duplicated copy of an operational database, without hand-written exports.
- **Built:** Airbyte CDC from the MySQL binlog into `RAW`, dbt staging views that keep the latest version of each row, marts (`fct_orders`, `dim_customers`, `daily_revenue`), and least-privilege roles for loading, transforming and reporting.
- **Proof:** 31 data-quality checks; the whole dbt project runs end to end on DuckDB in CI, with no cloud credentials.

**Integration & test-automation POCs** · `Python` `Playwright` `Maestro` `Docker`
- Ten POCs around one fictional retailer: REST catalog API, Playwright UI tests, Maestro mobile flows, SQL, Kafka retries with a dead-letter topic, AWS, an Airbyte connector, a TypeScript client and a Docker capstone.

</details>

<sub>🔒 These repositories are private for now. I am happy to walk through the code and architecture on a call.</sub>

### 🛠️ Tech stack

<p align="center">
  <img src="assets/tech.svg" alt="Tech stack. Integration: Apache Camel, Apache Kafka, webMethods, IBM API Gateway, REST APIs. Backend and web: Python, FastAPI, Java, Spring Boot, TypeScript, React, PostgreSQL. Testing: Playwright, Maestro, pytest, Hypothesis. Data: Snowflake, dbt, Airbyte, MySQL, SQL. Cloud and AI: AWS, Docker, GitHub Actions, Claude API." width="100%" />
</p>

### 🧭 Currently exploring

<p align="center">
  <img src="assets/exploring.svg" alt="Currently exploring: advanced Apache Camel (EIPs, error handling), deepening; event-driven Kafka (retries, dead letters), building; Snowflake and dbt (CDC, modelling, quality), building; AI integrations (Claude API, MCP, RAG), learning; full-stack apps (React, Next.js, TypeScript), learning." width="100%" />
</p>

### 📊 GitHub at a glance

<p align="center">
  <img src="assets/dashboard.svg" alt="GitHub stats across all repositories: commits, repositories, languages, and a chart of the most used languages" width="100%" />
</p>

<sub>Counted across all my repositories, private ones included. Last updated December 2026.</sub>

### 📜 Certifications

<p align="center">
  <img src="assets/certs.svg" alt="Certifications: AWS Certified Cloud Practitioner; Confluent Fundamentals for Apache Kafka; IBM webMethods Integration, B2B and API Gateway (basic courses)" width="100%" />
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"><img src="assets/footer.svg" alt="Let's build something reliable. Open to Backend, Integration, Test Automation and Cloud roles. Message me on LinkedIn." width="100%" /></a>
</p>

<p align="center">
  <img src="https://komarev.com/ghpvc/?username=Sunil994923&color=30363D&style=flat-square&label=profile+views" alt="Profile views" />
</p>
