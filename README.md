<p align="center">
  <img src="assets/hero.svg" alt="Sunil Kumar Thadapaneni, Software Engineer: integration, backend and data. Enterprise integrations with Camel, webMethods and Kafka; REST APIs that retry safely and never lose data; data pipelines from Airbyte to dbt to Snowflake; test automation with Playwright and Maestro." width="100%" />
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"><img src="assets/connect.svg" alt="Connect on LinkedIn" height="46" /></a>&nbsp;
  <a href="mailto:thadapanenisunil502@gmail.com"><img src="assets/email.svg" alt="Email thadapanenisunil502@gmail.com" height="46" /></a>
</p>

### 👋 About me

**I connect business systems so that orders and data move between them reliably**: integration first, with backend services and data pipelines around it.

- 💼 **Software Engineer, Enterprise Integration at Vkraft Software Services** (2025 – present): production integrations with Apache Camel, webMethods and Kafka across retail, healthcare and supply-chain domains, including migrating 15+ webMethods interfaces to Camel
- 🧱 **Outside work** I build the same patterns end to end: event-driven order services, an ELT pipeline into Snowflake, and an LLM code-review agent
- 🎓 **B.Tech, Electronics and Communication Engineering** (2019 – 2023)
- 🎯 **Open to** Software Engineer, Backend, Integration, Test Automation and Cloud Integration roles

<details>
<summary><b>How I work</b></summary>
<br>

- **Integration patterns, not point-to-point glue:** idempotent consumers, routers, wire taps and dead-letter channels, so a retry never creates a duplicate and a failure never loses a message.
- **Data mapping:** source-to-target payload transforms (JSLT, Velocity templates) checked against partner specifications.
- **Testing the boundaries:** partner and end-to-end integration testing at work; unit, contract, UI and data-quality tests in my projects, run in CI.
- **Troubleshooting in production:** following a message across systems and logs, and using Grafana dashboards for root-cause analysis.
- **Leaving things reusable:** documented routes and READMEs, so the next person can run and change them.

</details>

### 📌 Proof in numbers

<p align="center">
  <img src="assets/highlights.svg" alt="Proof in numbers: 15+ interfaces migrated from webMethods to Apache Camel in production; 180+ automated tests (pytest, Playwright, Maestro, JUnit); 31 data-quality checks (dbt tests on every pipeline build); 10 integration POCs (REST, Kafka, AWS, Docker)." width="100%" />
</p>

### 🚀 Selected projects

<p align="center">
  <img src="assets/projects.svg" alt="Selected projects: Order integration (Spring Boot, Camel, Kafka, FastAPI); AI code-review agent (Python, Claude API, GitHub Actions); MySQL to Snowflake pipeline (Airbyte, dbt, 31 data-quality checks); Integration and test-automation POCs (10 POCs); Start-up SaaS designs (5 system designs); GrabSlot multi-tenant court booking (TypeScript, Next.js, Prisma)." width="100%" />
</p>

<p align="center">
  <img src="assets/architecture/order-integration-hub.svg" alt="Order integration hub architecture: client posts an order to a Spring REST API, which publishes to the Kafka topic orders.inbound; a Camel processor de-duplicates (idempotent consumer), enriches and routes each order to orders.express or orders.standard, copies high-value orders to orders.review with a wire tap, and sends failures to orders.dlq." width="100%" />
</p>

<details>
<summary><b>Project deep-dives</b>: the problem, what I built, how it is proven, with architecture diagrams</summary>
<br>

**Order integration hub** · `Java 21` `Spring Boot` `Apache Camel` `Kafka`
- **Problem:** Kafka delivers messages at least once and downstream systems fail, yet no order may be duplicated or lost.
- **Built:** REST intake → Kafka → a Camel route with an idempotent consumer, content enricher, content-based router, a wire tap for high-value review, and a dead-letter topic that keeps the original payload for replay. The same flow is rebuilt in Python (FastAPI, Kafka, SQLite) with retries and a DLQ.
- **Proof:** JUnit tests run in CI on every change; the Python version has its own pytest suite.

**AI code-review agent** · `Python` `Claude API` `Pydantic` `GitHub Actions`
- **Problem:** chat-style AI reviewers return free text and comment on lines that are not in the diff, so GitHub rejects the review.
- **Built:** typed, schema-checked output; every finding is checked against the lines that actually changed; PR text is handled as data to resist prompt injection; one review per PR with inline comments, as a CLI or a GitHub Action.
- **Proof:** tests run in CI.

<img src="assets/architecture/ai-code-review-agent.svg" alt="AI code-review agent architecture: a GitHub pull request diff is parsed with line numbers, filtered by ignore rules and a size budget, reviewed by Claude with structured output, validated against the changed lines, and rendered as one review with inline comments posted back to the pull request." width="100%" />

**MySQL → Snowflake pipeline** · `Airbyte` `dbt` `Snowflake` `MySQL`
- **Problem:** analytics needs a clean, de-duplicated copy of an operational database, without hand-written exports.
- **Built:** Airbyte CDC from the MySQL binlog into `RAW`, dbt staging views that keep the latest version of each row, marts (`fct_orders`, `dim_customers`, `daily_revenue`), and least-privilege roles for loading, transforming and reporting.
- **Proof:** 31 data-quality checks; the whole dbt project runs end to end on DuckDB in CI, with no cloud credentials.

<img src="assets/architecture/mysql-snowflake-pipeline.svg" alt="MySQL to Snowflake ELT pipeline architecture: MySQL binlog changes are replicated by Airbyte CDC into the RAW schema, modelled by dbt into STAGING views and ANALYTICS marts read by BI, with 31 dbt data-quality tests that also run on DuckDB in CI." width="100%" />

**Integration & test-automation POCs** · `Python` `Playwright` `Maestro` `Docker`
- Ten POCs around one fictional retailer: REST catalog API, Playwright UI tests, Maestro mobile flows, SQL, Kafka retries with a dead-letter topic, AWS, an Airbyte connector, a TypeScript client and a Docker capstone.

</details>

<sub>🔒 These repositories are private for now. I am happy to walk through the code and architecture on a call.</sub>

### 🛠️ Tech stack

<p align="center">
  <img src="assets/tech.svg" alt="Tech stack. Used at work: Apache Camel, Apache Kafka, webMethods, IBM API Gateway, REST APIs, Docker, Kubernetes, Jenkins, Grafana, Azure. Personal projects: Python, FastAPI, Java, Spring Boot, TypeScript, React, PostgreSQL, JUnit 5, pytest, Playwright, Maestro, Hypothesis, Snowflake, dbt, Airbyte, MySQL, SQL, GitHub Actions, Terraform, AWS, Claude API." width="100%" />
</p>

### 🧭 What I'm exploring

<p align="center">
  <img src="assets/exploring.svg" alt="Currently exploring: advanced Apache Camel (EIPs, error handling), deepening; event-driven Kafka (retries, dead letters), building; data pipelines (Airbyte, dbt, Snowflake), building; AI agents (Claude API, MCP, RAG), learning; full-stack apps (React, Next.js, TypeScript), learning." width="100%" />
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
