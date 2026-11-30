# Case study: Enterprise CRM Transformation, Salesforce to Low-Code CRM

> **How to read this.** This case study is based on a real implementation I took part in as a
> Product Associate at a low-code enterprise application company. It was a team delivery. To
> protect the client, the business is retold here as **Helixa Cloud**, a fictional company, and
> every name, number and screen in this repository is synthetic. No client data, workflows,
> configuration or code are reproduced.

## Context

A large B2B sales organisation ran its Sales and Support processes on Salesforce. Over time the
setup had become expensive to license and slow to change. Several business units, each with its
own way of selling, shared one generic data model.

The goal was to move Sales CRM and Support CRM onto a custom application on a low-code
platform, keep every business unit running through the cut-over, and give leadership reporting
they could trust from the first day.

| | |
|---|---|
| Scope | Sales CRM and Support CRM across multiple business units and sales motions |
| Timeline | Project start to go-live in about **27 days** |
| Delivery | Implementation team on the platform side, working with client stakeholders and SMEs |
| After go-live | Hypercare, change requests, dashboard enhancements, Studio → Runtime releases |

## My role

I was one member of the implementation team. My contributions:

- **Requirements:** joined discussions with business stakeholders and SMEs to understand each
  unit's process, and clarified requirements on behalf of the team.
- **Configuration:** configured business objects, forms, fields and attributes, object
  relationships and application workflows on the platform.
- **Access:** helped set up user access and permission requirements (role-based access).
- **Reporting:** worked on the CRM dashboards with stakeholders, including a morning-brief
  view, agent execution, account and opportunity pipeline, and extensions to a sales-insights
  dashboard.
- **Data and integrations:** investigated data-mapping and integration issues, such as
  spreadsheet ↔ CRM record mapping and missing account mappings.
- **Quality and release:** took part in UAT and production-readiness checks, and coordinated
  Studio → Runtime (staging → production) migrations.
- **Post go-live:** supported hypercare, change requests and continuous improvements, including
  dashboard enhancements based on client feedback.

I did not design the overall solution architecture alone, and I did not perform the data
migration myself.

## Approach (generalised)

1. **Discovery.** For each business unit, map the stages, the hand-offs and the questions
   managers ask every day.
2. **Common core, unit-specific edges.** Use one data model for accounts, opportunities and
   activities, and add the differences per unit as attributes and workflow variations rather
   than separate apps.
3. **Configure, then validate with users.** Build quickly on the platform and walk SMEs through
   working screens instead of documents.
4. **Reporting as a first-class deliverable.** Agree on metric definitions, such as what
   "open pipeline" and "needs attention" mean, before building charts.
5. **Controlled releases.** Change in staging, run UAT, then promote to production, the same way
   for every change after go-live.

## What this repository demonstrates

The dashboards in this repo are my own Python rebuild of the reporting part of such a program.
They show the same ideas built without a platform:

| Real-world need | Implemented here as |
|---|---|
| "What should I look at this morning?" | Morning Brief page plus a rule-based attention list (`metrics.attention_items`) |
| Agent execution monitoring | Rep scorecard, quota pro-rating, effort-vs-outcome view |
| Account and opportunity pipeline views | Stage funnel, account roll-up, Account 360 |
| Consistent filters across every report | One `DashboardFilters` definition applied to every table |
| Agreed metric definitions | [metric-definitions.md](metric-definitions.md), enforced by unit tests |

## Lessons I took from the project

- **Definitions before dashboards.** Most dashboard debates are really about definitions.
  Writing them down first saves rework.
- **Snapshot vs period.** "Open pipeline" is a snapshot, while "won this quarter" is a period
  metric. Mixing them on one filter confuses users, so this dashboard keeps them explicitly
  separate.
- **Staging discipline pays off after go-live.** Most of the work comes after go-live as change
  requests, and a predictable release path keeps them safe.
