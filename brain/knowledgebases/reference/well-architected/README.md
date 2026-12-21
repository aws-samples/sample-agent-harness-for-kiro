---
date: 2026-03-20
type: reference-framework
tags:
  - type/reference-framework
  - domain/well-architected
  - status/active
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# AWS Well-Architected Framework

The AWS Well-Architected Framework provides a consistent approach for evaluating cloud architectures against best practices. This index lists 57 questions across 6 pillars, as the framework stood in November 2024.

Source: [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/framework.html) (AWS site terms). Attribution: the question titles in the pillar files are quoted from the AWS Well-Architected Framework, Amazon Web Services, Inc. The descriptions around them are in our own words. We checked the titles against the public pages in the Internet Archive copies of those pages (snapshots from 2023 to 2025): 45 of the 57 were found there and all 45 match word for word; the other 12 were not in the archive and are unchecked.

The framework has since been restructured, so the numbering and some questions have changed. A question links to its live page only when that page covers the same subject (all of SEC and REL, COST 1, 5, 6 and 7, and PERF 2 to 4). Every other question links to its pillar page. Check the current framework before you rely on a question id.

## Pillars

| Pillar | Questions | Best Practice Areas | File |
|--------|-----------|-------------------|------|
| [[01-operational-excellence\|Operational Excellence]] | OPS 1-11 (11) | Organization, Prepare, Operate, Evolve | 01 |
| [[02-security\|Security]] | SEC 1-11 (11) | Foundations, IAM, Detection, Infra, Data, Incident, AppSec | 02 |
| [[03-reliability\|Reliability]] | REL 1-13 (13) | Foundations, Workload Arch, Change Mgmt, Failure Mgmt | 03 |
| [[04-performance-efficiency\|Performance Efficiency]] | PERF 1-5 (5) | Selection, Compute, Data, Network, Process | 04 |
| [[05-cost-optimization\|Cost Optimization]] | COST 1-11 (11) | CFM, Awareness, Resources, Demand, Optimize | 05 |
| [[06-sustainability\|Sustainability]] | SUS 1-6 (6) | Region, Demand, Software, Data, Hardware, Process | 06 |

**Total: 57 questions**

## How to Use in Well-Architected Reviews (WARs)

1. Use the `WAR` prompt to prep for a review
2. Select relevant pillars based on customer priorities
3. Walk through questions in each best practice area
4. Document findings in meeting notes with question IDs (e.g., "REL 9: no backup strategy")
5. Use the [AWS Well-Architected Tool](https://aws.amazon.com/well-architected-tool/) to formally record the review

## Pillar Whitepapers

- [Operational Excellence](https://docs.aws.amazon.com/wellarchitected/latest/framework/operational-excellence.html)
- [Security](https://docs.aws.amazon.com/wellarchitected/latest/framework/security.html)
- [Reliability](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html)
- [Performance Efficiency](https://docs.aws.amazon.com/wellarchitected/latest/framework/performance-efficiency.html)
- [Cost Optimization](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost-optimization.html)
- [Sustainability](https://docs.aws.amazon.com/wellarchitected/latest/sustainability-pillar/sustainability-pillar.html)

## Full framework text (link, not copy)

The full whitepaper, the Amazon EKS Best Practices Guide and the Amazon OpenSearch Service lens are
not copied into this kit (their licences do not allow relicensing). Read them at the source:
- Well-Architected Framework: https://docs.aws.amazon.com/wellarchitected/latest/framework/framework.html
- Amazon EKS Best Practices Guide: https://docs.aws.amazon.com/eks/latest/best-practices/introduction.html
- Amazon OpenSearch Service lens: https://docs.aws.amazon.com/wellarchitected/latest/amazon-opensearch-service-lens/amazon-opensearch-service-lens.html

To work offline, fetch a page on demand into a gitignored cache instead of committing a copy.
