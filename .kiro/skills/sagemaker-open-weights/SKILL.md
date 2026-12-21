---
name: sagemaker-open-weights
description: 'Deploy and talk about hosting open-weights / Hugging Face LLMs (Llama, Qwen, Mistral, gpt-oss, GLM, Kimi) on Amazon SageMaker AI real-time endpoints. The modern, non-notebook path. Use when: ''host an open model on SageMaker'', ''deploy Qwen/Llama/gpt-oss to an endpoint'', ''SageMaker vs Bedrock for open weights'', ''can we run GLM/Kimi on SageMaker'', ''instance sizing for an LLM endpoint'', or building/presenting on SageMaker open-weights hosting. Evidence-first: every perishable fact is live-verified and cited.'
metadata:
  agent: zeus
  aliases:
  - sagemaker open weights
  - open weights on sagemaker
  - host open model
  - sagemaker endpoint sizing
  - open-weights reframe
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# SageMaker Open-Weights Deployment Skill

The reusable knowledge for hosting open-weights LLMs on **Amazon SageMaker AI real-time endpoints**
in your own account/VPC: and the reframe story (*"SageMaker isn't just notebooks anymore"*).

## Ground truth (read these first)

- Your own cited brain note for this domain (e.g. `knowledgebases/sagemaker-open-weights.md`), with
  deploy surfaces, caveats, the Bedrock comparison and an instance-sizing matrix. Every perishable claim
  carries its source URL and a verified date.
- The AWS docs and blog posts listed at the end of this skill.

## Brain Trust Rule (MANDATORY for this domain)

Model versions, GPU specs, GA dates, JumpStart catalog membership, and pricing are **perishable**.
Before asserting any of them externally, RE-VERIFY live against the authoritative source. Treat any brain
fact older than a few weeks as needing a refresh.
Flag what you cannot confirm; never assert a model version or instance spec from memory.

## The four deploy surfaces (pick by need)

1. **JumpStart one-click / HF deep-link**: catalog models, pre-configured, no container/instance config.
2. **Python SDK `ModelBuilder`**: `from_jumpstart_config` -> `.build()` -> `.deploy()` -> `.invoke()`.
3. **HF Deep Learning Container (vLLM/SGLang/TGI)**: point a `Model` at the DLC ECR image, configure via
   `SM_VLLM_*` env vars; this is the **bring-your-own-weights** path (and how you host GLM/Kimi).
4. **CDK / IaC one-stack -> endpoint**: model + endpoint-config + endpoint + autoscaling + CloudWatch
   in a single stack. Scriptable, repeatable, teardown-verified.

## The reframe, in one breath

A SageMaker real-time endpoint is a **managed, IAM-secured HTTPS service in your own account/VPC** that
comes up in **minutes**, speaks `/ping` + `/invocations` (with an OpenAI-compatible `…/openai/v1`
bearer-token URL for agent harnesses like Strands), and hosts **any** open-weights container with your
own serving stack. Not a notebook. Not a toy.

## The two honest trade-offs (never hide these)

- **GPU quota/availability gates the deploy**: no `ml.g6e`/`p5` quota in-region = it fails, any surface.
- **Per-endpoint-hour billing while running** (idle included): mitigate with scale-to-zero / right-size.
  This is the key contrast with Bedrock's serverless per-token model.

## vs Bedrock (the clean dividing line)

- **Bedrock** = serverless managed catalog (pay-per-token) + Custom Model Import of *standard causal-LM
  checkpoints only*.
- **SageMaker AI real-time** = host *any* open-weights container (custom vLLM/SGLang/TGI flags/parsers) in
  your own account/VPC, billed per endpoint-hour.

## Instance sizing (starting points: verify + load-test)

Shorthand (verify against current instance docs): ~2-8B -> `ml.g6.xlarge` (or CPU `ml.m5.2xlarge`);
8-34B -> `ml.g6e.xlarge`..`12xlarge`; gpt-oss-120B / Llama-70B -> `ml.g6e.48xlarge` or `ml.p5.48xlarge`;
GLM-4.6 (357B) / Kimi K2 (1T MoE) -> `ml.p5.48xlarge` / `ml.p5e.48xlarge` multi-node, BYO-weights.

## GLM / Kimi (the honest answer)

Neither is in the JumpStart catalog. Deploy via the generic **vLLM-DLC / CDK bring-your-own-weights**
path: same endpoint mechanics, no one-click tile. Verify the exact version tag live before naming one; never
assert a model version from memory.

## Key source URLs (re-verify before external use)

- JumpStart 2026 YTD: aws.amazon.com/blogs/machine-learning/amazon-sagemaker-jumpstart-2026-year-to-date-in-review/
- Deploy HF with coding agents: aws.amazon.com/blogs/machine-learning/deploy-hugging-face-models-on-amazon-sagemaker-ai-with-coding-agents/
- Strands on SageMaker (HF): huggingface.co/blog/alvarobartt/agents-on-aws-sagemaker
- Agent harnesses (HF docs): huggingface.co/docs/sagemaker/en/agents/agent-harnesses
- ModelBuilder (AWS docs): docs.aws.amazon.com/sagemaker/latest/dg/jumpstart-foundation-models-use-python-sdk-model-class.html
