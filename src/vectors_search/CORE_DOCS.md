# CORE_DOCS manifest

`CORE_DOCS` in `eval_recall.py` holds 123 documents: `core_1`..`core_20` are the original Day 34 set (short single-sentence facts) and `core_21`..`core_123` were added on 2026-12-10 to make the retrieval eval harder and more varied.

All added content is synthetic. Companies, people, products (for example Zolvarin, Veridian Trace), lot numbers, invoice numbers and case IDs are invented. Do not treat any number in them as a real-world fact.

Each added doc keeps the existing schema (`doc_id`, `content`, `category`, `metadata`). `category` is the domain, and `metadata` also carries `domain`, `type`, `hard_case` and `lang`, so you can filter or break results down by them.

`eval/queries.json` has an extra `category` field on every query (the eval code ignores it): `baseline` for the original 20, then the hard-case type below.

## Counts

**Domain** (added docs): supply_chain 16, cloud_ml 14, energy 14, finance 12, healthcare_pharma 11, customer_support 9, food_safety 9, hr 9, legal 9

**Doc type** (added docs): policy 20, faq 19, report 17, email 12, table 12, manual 7, contract 6, meeting_notes 6, changelog 3, runbook 1

**Hard case** (added docs): plain 31, version_conflict 15, near_duplicate 10, negation 10, exact_id 9, paraphrase 9, multilingual 8, acronym 6, multi_hop 5

**Language** (added docs): en 95, es 4, fr 4

**Queries** (104 total): baseline 20, exact_id 12, domain_fact 9, negation 9, paraphrase 9, multilingual 8, near_duplicate 8, version_conflict 8, table_number 6, acronym 5, multi_hop 5, long_doc 3, cross_lingual 2

## Hard-case meanings

- `near_duplicate`: same template, different numbers, dates or names. Only one is right for a given query.
- `version_conflict`: an older and a newer doc disagree. The query asks for the current value, so the newer doc is the answer.
- `negation`: the answer hinges on a 'not', 'exempt' or 'no requirement' statement.
- `exact_id`: the query holds an identifier (invoice, lot, case, alarm). BM25 should do well, dense retrieval less so.
- `paraphrase`: the query uses different wording from the doc (some words still overlap). Meant to favour dense retrieval over BM25; in the 10 Dec run BM25 still did well, so treat this as a mild test.
- `acronym`: abbreviation versus spelled-out term or a synonym (EnPI, PSI, DSO, GDP).
- `multi_hop`: two docs are needed. `relevant_ids` lists both, so recall@k is the fraction found.
- `multilingual`: French or Spanish doc. Queries tagged `multilingual` are in the same language, `cross_lingual` queries are in English. The default embedding model (all-MiniLM-L6-v2) is English-focused, so expect weak results here.
- `table_number` and `long_doc`: number-heavy rows, and a fact deep inside a long doc (the embedding model truncates long input).
- `plain`: no special difficulty; `domain_fact` queries use these.

## Documents by domain

### cloud_ml

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_21 | manual | plain | en | Runbook KB-OPS-12, Knowledge Base ingestion failures. Symptom: an inge... |
| core_22 | table | exact_id | en | Planning table PT-VEC-2026 (illustrative estimates, not quotes). Month... |
| core_23 | faq | paraphrase | en | FAQ: When is a second-stage ranker worth adding? Answer: add it once f... |
| core_24 | meeting_notes | plain | en | Meeting notes, retrieval working group, 8 Dec 2026. Attendees: Priya N... |
| core_25 | changelog | version_conflict | en | CHANGELOG gateway-service, version 1.1.0 (released 2026-11-30). Added:... |
| core_26 | policy | negation | en | Policy ML-POL-07, idle inference endpoints. Any real-time inference en... |
| core_27 | policy | negation | en | Security standard SEC-IAM-21: the knowledge-base ingestion role kb-ing... |
| core_28 | report | acronym | en | Monitoring note: the Population Stability Index (PSI), sometimes calle... |
| core_29 | report | version_conflict | en | Model card churn-model v1.3. Trained on data to 2026-06-30. Validation... |
| core_30 | report | version_conflict | en | Model card churn-model v1.4. Trained on data to 2026-09-15. Validation... |
| core_31 | faq | exact_id | en | Troubleshooting entry TS-CI-044. The deploy workflow fails at the cred... |
| core_32 | runbook | exact_id | en | Alarm ALM-GW-5XX-017 fires when the gateway 5xx error rate exceeds 2 p... |
| core_33 | faq | paraphrase | en | FAQ: Can I run a small language model on my own laptop for experiments... |
| core_34 | table | plain | en | Storage arithmetic for embeddings. A 384-dimensional float32 vector ta... |

### customer_support

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_108 | faq | paraphrase | en | FAQ: I cannot sign in to my account. Use the 'forgot password' link on... |
| core_109 | email | exact_id | en | Ticket CASE-88213, summary. Customer reports that QR labels on a palle... |
| core_110 | table | version_conflict | en | Support SLA v1 (2026-03-01). Priority 1: first response within 30 minu... |
| core_111 | table | version_conflict | en | Support SLA v2 (2026-11-01), supersedes v1. Priority 1: first response... |
| core_112 | manual | paraphrase | en | Troubleshooting guide: a label will not scan. 1. Check that the code i... |
| core_113 | meeting_notes | plain | en | Support team weekly, 7 Dec 2026. Contact reasons last week out of 412 ... |
| core_114 | email | plain | en | Subject: Sorry for the delay. Dear customer, we are sorry that your re... |
| core_115 | policy | negation | en | Refund policy CS-POL-04. Customers can request a full refund within 30... |
| core_118 | faq | multilingual | fr | FAQ : comment réinitialiser mon mot de passe ? Cliquez sur « mot de pa... |

### energy

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_50 | manual | plain | en | Procedure EN-PRO-02, energy review under ISO 50001. Purpose: identify ... |
| core_51 | faq | acronym | en | FAQ: What is an EnPI? An energy performance indicator is the measure u... |
| core_52 | table | plain | en | Plant 2 electricity by month, 2026, in MWh. Jan 412, Feb 388, Mar 401,... |
| core_53 | meeting_notes | plain | en | Energy team meeting, 24 Nov 2026. A night-time ultrasonic survey found... |
| core_54 | report | exact_id | en | Internal audit report IA-2026-07, energy management system. Finding NC... |
| core_55 | report | near_duplicate | en | Compressed air leak survey 2025, Plant 2. Leakage measured at 22 perce... |
| core_56 | report | near_duplicate | en | Compressed air leak survey 2026, Plant 2. Leakage measured at 14 perce... |
| core_57 | policy | negation | en | Policy EN-POL-05, building setpoints. Heating setpoint 21 degrees Cels... |
| core_58 | faq | paraphrase | en | Technical note: a variable speed drive, also sold as an inverter drive... |
| core_59 | email | version_conflict | en | Subject: 2026 electricity tariff. The 2026 contract rates are: day rat... |
| core_60 | email | version_conflict | en | Subject: Tariff change from 1 January 2027. The new rates replace the ... |
| core_61 | report | multi_hop | en | Management review minute: Plant 2 uses calendar year 2023 as its energ... |
| core_62 | report | multi_hop | en | Annual summary 2023, Plant 2: electricity consumption totalled 4.82 GW... |
| core_122 | report | multilingual | es | Informe de consumo energético de la planta 3, noviembre de 2026. El co... |

### finance

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_63 | table | exact_id | en | INVOICE INV-2026-004417. Supplier: Kestrel Analytics Ltd. Customer: Te... |
| core_64 | table | near_duplicate | en | INVOICE INV-2026-004471. Supplier: Kestrel Analytics Ltd. Customer: Te... |
| core_65 | email | multi_hop | en | Credit note CN-2026-0093 issued by Kestrel Analytics Ltd on 2026-11-02... |
| core_66 | policy | negation | en | Expense policy FIN-POL-03. Meals while travelling are reimbursed up to... |
| core_67 | table | plain | en | Budget against actual, third quarter 2026, in thousand GBP. Engineerin... |
| core_68 | report | plain | en | Cash flow commentary, October 2026. Opening cash was 212,400 GBP. Cust... |
| core_69 | faq | version_conflict | en | FAQ (version of 2026-01-15): who approves a purchase order? Under 500 ... |
| core_70 | faq | version_conflict | en | FAQ (version of 2026-10-01, supersedes the 15 January version): who ap... |
| core_71 | email | plain | en | Subject: Supplier payment run moved. Hello, the Friday supplier paymen... |
| core_72 | faq | acronym | en | Metric definition: days sales outstanding (DSO), also called debtor da... |
| core_73 | changelog | plain | en | Ledger module release notes 5.2. New: automatic matching of bank lines... |
| core_121 | policy | multilingual | es | Política de gastos de viaje. Las comidas durante los viajes se reembol... |

### food_safety

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_100 | manual | plain | en | HACCP plan extract, cooked chicken line. Hazard: survival of Salmonell... |
| core_101 | policy | near_duplicate | en | Cooking guidance FS-GD-04, whole-muscle beef steaks. The outer surface... |
| core_102 | policy | plain | en | Cooling SOP FS-SOP-09. Cooked food that will be stored must be cooled ... |
| core_103 | table | plain | en | Allergen matrix, bakery products (synthetic). Product, contains. Sunri... |
| core_104 | report | exact_id | en | Incident report IR-2026-0912. The metal detector on packing line 5 rej... |
| core_105 | email | plain | en | Subject: Supplier audit result, Brightwater Foods. The third-party aud... |
| core_106 | policy | negation | en | Fitness-to-work rule FS-POL-02. Staff with diarrhoea or vomiting must ... |
| core_107 | faq | paraphrase | en | FAQ: What is the difference between use-by and best-before dates? A us... |
| core_117 | manual | multilingual | fr | Procédure de rappel de produit alimentaire. En cas de non-conformité g... |

### healthcare_pharma

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_90 | manual | plain | en | SOP PH-CC-03, cold-chain storage of vaccines at the clinic pharmacy. S... |
| core_91 | faq | near_duplicate | en | Patient information, Zolvarin 20 mg tablets (fictional medicine). Take... |
| core_92 | faq | near_duplicate | en | Patient information, Zolvarin 40 mg tablets (fictional medicine). Take... |
| core_93 | policy | negation | en | Prescribing note PN-17 for Zolvarin (fictional medicine). Zolvarin is ... |
| core_94 | report | exact_id | en | Adverse event report AE-2026-0381 (anonymised, synthetic). A patient o... |
| core_95 | email | exact_id | en | Subject: Product recall notice, batch HP-ZV-2209. Halcyon Pharma Ltd i... |
| core_96 | faq | acronym | en | Glossary: GDP here means Good Distribution Practice, the rules for sto... |
| core_97 | table | plain | en | Stability study ST-ZV-20, Zolvarin 20 mg stored at 25 degrees Celsius ... |
| core_98 | meeting_notes | plain | en | Pharmacovigilance committee, 1 Dec 2026. Reviewed 14 new case reports,... |
| core_99 | faq | paraphrase | en | FAQ: What information is inside the two-dimensional barcode on a medic... |
| core_123 | faq | multilingual | es | Preguntas frecuentes: ¿a qué temperatura se deben conservar las vacuna... |

### hr

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_82 | policy | version_conflict | en | Leave policy HR-POL-01 (2026 edition). Full-time staff receive 25 days... |
| core_83 | policy | version_conflict | en | Leave policy HR-POL-01 (2027 edition, effective 2027-01-01, supersedes... |
| core_84 | policy | negation | en | Hybrid working policy HR-POL-06. Staff are expected in the office on T... |
| core_85 | faq | paraphrase | en | FAQ: How much time off do new parents get? Birth parents receive 26 we... |
| core_86 | email | plain | en | Subject: Welcome to the team. Hi Mateo, we are excited that you start ... |
| core_87 | meeting_notes | plain | en | Performance calibration meeting, 2 Dec 2026. 46 employees reviewed. Di... |
| core_88 | table | plain | en | Salary bands 2027 (synthetic), annual, GBP. Level 1: 28,000 to 36,000.... |
| core_89 | policy | plain | en | Speaking-up procedure HR-POL-09. Concerns about fraud, safety or misco... |
| core_116 | policy | multilingual | fr | Politique de congés de la société Larkfield, édition 2026. Les salarié... |

### legal

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_74 | contract | near_duplicate | en | Master services agreement MSA-0417 between Kestrel Analytics Ltd and T... |
| core_75 | contract | near_duplicate | en | Master services agreement MSA-0522 between Larkfield Textiles and Norv... |
| core_76 | contract | version_conflict | en | Amendment No. 2 to MSA-0417, effective 2026-08-01. Clause 9.2 is repla... |
| core_77 | contract | negation | en | Mutual non-disclosure agreement NDA-2026-031. Confidentiality obligati... |
| core_78 | contract | acronym | en | Data processing addendum, clause 7. The processor shall notify the con... |
| core_79 | policy | plain | en | Contract approval policy LEG-POL-02. Legal review is mandatory for any... |
| core_80 | meeting_notes | plain | en | Notes of call with Orbis Parts Co., 3 Dec 2026. Orbis accepted a servi... |
| core_81 | email | plain | en | Subject: Renewal notice, Software licence SL-8801. This licence renews... |
| core_119 | contract | multilingual | fr | Contrat cadre de prestation CP-0933, article 12 : chaque partie peut r... |

### supply_chain

| doc_id | type | hard case | lang | starts with |
|---|---|---|---|---|
| core_35 | manual | plain | en | Veridian Trace Operator Manual, section 4: issuing a batch certificate... |
| core_36 | report | near_duplicate | en | Batch certificate VT-A19-0042. Product: frozen garden peas, 1 kg retai... |
| core_37 | report | near_duplicate | en | Batch certificate VT-B07-0042. Product: frozen garden peas, 1 kg retai... |
| core_38 | faq | paraphrase | en | FAQ: What does a scan anomaly mean? An anomaly is raised when one uniq... |
| core_39 | policy | negation | en | Verification guidance VG-03. A label whose check digit fails is not au... |
| core_40 | policy | plain | en | Procedure CP-11, suspected counterfeit escalation. Within 4 hours of a... |
| core_41 | changelog | version_conflict | en | Veridian Trace API changelog, v2.3 (2026-10-20). The scan endpoint rat... |
| core_42 | policy | version_conflict | en | Service level SLA-VT-01, effective 2026-01-01. The 95th-percentile ver... |
| core_43 | policy | version_conflict | en | Service level SLA-VT-02, effective 2026-07-01, supersedes SLA-VT-01. T... |
| core_44 | email | plain | en | Subject: Recall drill result, lot VT-C33-0108. Hi all, we ran the quar... |
| core_45 | report | plain | en | Excursion report XR-2026-118. Reefer container MCL-4471 recorded 9.4 d... |
| core_46 | faq | acronym | en | FAQ: What is aggregation in traceability data? Aggregation records whi... |
| core_47 | email | multi_hop | en | Supplier note: all spare brake discs from Orbis Parts Co. destined for... |
| core_48 | report | multi_hop | en | Site profile DC-Lyon. Certified for ambient and chilled handling, with... |
| core_49 | table | plain | en | Scan statistics, third quarter 2026 (synthetic). Region, valid scans, ... |
| core_120 | report | multilingual | es | Certificado de lote VT-E21-0310. Producto: aceite de oliva virgen extr... |

## Tooling added 2026-12-10

- `eval/export_core_docs.py`: writes each `CORE_DOCS` entry as `<doc_id>.txt` plus a Bedrock Knowledge Base sidecar `<doc_id>.txt.metadata.json` (`{"metadataAttributes": {...}}` with doc_id, category, domain, type, hard_case, lang). Default output `data/core_docs_export/` (gitignored). `--include-distractors` adds the 280 distractors (403 docs). `--map-results <retrieve.json>` maps saved Bedrock Retrieve results back to doc_ids. It never runs AWS; it prints the `aws s3 sync ... --profile agent-toolkit` command.
- `eval/category_breakdown.py`: runs BM25, local dense (all-MiniLM-L6-v2) and hybrid in-process and prints recall@5, recall@10, MRR and nDCG@10 overall and per query `category` from `eval/queries.json`. Options: `--retriever bm25|dense|hybrid|all`, `--k`, `--distractors`/`--no-distractors`, `--json-out`.
