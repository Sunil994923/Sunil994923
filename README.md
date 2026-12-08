<p align="center">
  <img src="assets/hero.svg" alt="Sunil Kumar Thadapaneni, Software Engineer: integration, backend and data. Open to work. Integrations that never lose data." width="100%" />
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"><img src="assets/linkedin.svg" alt="LinkedIn: connect and view my experience" height="64" /></a>&nbsp;&nbsp;
  <a href="mailto:thadapanenisunil502@gmail.com"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/email.svg" /><img src="assets/light/email.svg" alt="Email thadapanenisunil502@gmail.com" height="64" /></picture></a>
</p>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/proof.svg" /><img src="assets/light/proof.svg" alt="Proof in numbers: 15+ interfaces migrated from webMethods to Apache Camel in production; 180+ automated tests (pytest, Playwright, Maestro, JUnit); 31 data-quality checks (dbt tests on every build); 10 integration POCs (REST, Kafka, AWS, Docker)." width="100%" /></picture>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repos-heading.svg" /><img src="assets/light/repos-heading.svg" alt="Featured repositories" width="100%" /></picture>

<p>
  <a href="https://github.com/Sunil994923/engineering-portfolio/tree/main/projects/order-integration-hub"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-order-integration-hub.svg" /><img src="assets/light/repo-order-integration-hub.svg" alt="order-integration-hub (Java)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/engineering-portfolio/tree/main/projects/python-order-integration-platform"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-python-order-integration-platform.svg" /><img src="assets/light/repo-python-order-integration-platform.svg" alt="python-order-integration-platform (Python)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/engineering-portfolio/tree/main/projects/ai-code-review-agent"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-ai-code-review-agent.svg" /><img src="assets/light/repo-ai-code-review-agent.svg" alt="ai-code-review-agent (Python)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/snowflake-data-engineering/tree/main/mysql-snowflake-pipeline"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-mysql-snowflake-pipeline.svg" /><img src="assets/light/repo-mysql-snowflake-pipeline.svg" alt="mysql-snowflake-pipeline (Python)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/engineering-portfolio/tree/main/projects/integration-backend-pocs"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-integration-backend-pocs.svg" /><img src="assets/light/repo-integration-backend-pocs.svg" alt="integration-backend-pocs (Python)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/integration-knowledge-base"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-integration-knowledge-base.svg" /><img src="assets/light/repo-integration-knowledge-base.svg" alt="integration-knowledge-base (Apache Camel)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/devops-cloud-labs"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-devops-cloud-labs.svg" /><img src="assets/light/repo-devops-cloud-labs.svg" alt="devops-cloud-labs (Python)" width="49%" /></picture></a>
  <a href="https://github.com/Sunil994923/engineering-portfolio/tree/main/system-designs/startup-saas"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/repo-startup-saas.svg" /><img src="assets/light/repo-startup-saas.svg" alt="startup-saas (System design)" width="49%" /></picture></a>
</p>

<details>
<summary><b>Architecture of selected projects</b></summary>
<br />

**`order-integration-hub`**

```mermaid
flowchart LR
  C([Client]) -->|POST /orders| API[REST API<br/>validation]
  API --> K[(orders.inbound<br/>Kafka)]
  K --> CM{{Camel route<br/>idempotent · enrich}}
  CM -->|express| E[(orders.express)]
  CM -->|standard| S[(orders.standard)]
  CM -.->|wire tap| R[(orders.review)]
  CM -.->|retries exhausted| D[(orders.dlq)]
```

<sub>No duplicates (idempotent consumer) · no silent loss (retries, then `orders.dlq`) · full traceability (wire tap to `orders.review`)</sub>

**`ai-code-review-agent`**

```mermaid
sequenceDiagram
  autonumber
  participant GH as GitHub PR
  participant GA as GitHub Actions
  participant AG as Review agent
  participant CL as Claude API
  GH->>GA: pull request opened
  GA->>AG: run with the diff
  AG->>CL: diff + review prompt
  CL-->>AG: typed findings
  AG->>AG: keep findings that match the diff
  AG->>GH: line-level comments
```

<sub>Typed findings, not free text · every finding checked against the diff · comments land on the changed line</sub>

**`mysql-snowflake-pipeline`**

```mermaid
flowchart LR
  M[(MySQL)] -->|CDC| A[Airbyte]
  A --> RAW[(Snowflake<br/>raw)]
  RAW --> STG[dbt staging]
  STG --> MART[(dbt marts)]
  STG -.-> T{{31 dbt tests}}
  MART -.-> T
```

<sub>Incremental (Airbyte CDC) · layered (dbt staging, then marts) · 31 data-quality checks on every build</sub>

</details>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/tech.svg" /><img src="assets/light/tech.svg" alt="Tech stack. Used at work: Apache Camel, Apache Kafka, webMethods, IBM API Gateway, REST APIs, Docker, Kubernetes, Jenkins, Grafana, Azure. Personal projects: Python, FastAPI, Java, Spring Boot, TypeScript, React, PostgreSQL, JUnit 5, pytest, Playwright, Maestro, Hypothesis, Snowflake, dbt, Airbyte, MySQL, SQL, GitHub Actions, Terraform, AWS, Claude API." width="100%" /></picture>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/exploring.svg" /><img src="assets/light/exploring.svg" alt="What I am exploring: advanced Apache Camel (EIPs, error handling), deepening; event-driven Kafka (retries, dead letters), building; data pipelines (Airbyte, dbt, Snowflake), building; AI agents (Claude API, MCP, RAG), learning; full-stack apps (React, Next.js, TypeScript), learning." width="100%" /></picture>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/glance.svg" /><img src="assets/light/glance.svg" alt="GitHub at a glance: commits this year and most used languages, across all repositories including private ones." width="100%" /></picture>

<br />

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/certs.svg" /><img src="assets/light/certs.svg" alt="Certifications: AWS Certified Cloud Practitioner; Confluent Fundamentals for Apache Kafka; IBM webMethods Integration, B2B and API Gateway (basic courses)." width="100%" /></picture>

<br />

<a href="https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/cta.svg" /><img src="assets/light/cta.svg" alt="Let's build something reliable. Open to Backend, Integration, Test Automation and Cloud roles. Message me on LinkedIn." width="100%" /></picture></a>

<p align="center">
  <img src="https://komarev.com/ghpvc/?username=Sunil994923&color=30363D&style=flat-square&label=profile+views" alt="Profile views" />
</p>
