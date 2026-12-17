---
name: ai-disclosure-classifier
description: Classifies sentences from 10-K filings that mention artificial intelligence as Current, Plan, Demand, Risk, Generic or NotAI. Use when the user asks to classify or label AI sentences in 10-Ks.
---

# Classifying AI disclosures in 10-K filings

Label each sentence record (`id`, `target`, `prev`, `next`, `subheading`) with one of six classes: Current, Plan,
Demand, Risk, Generic, NotAI. Label only the `target` sentence.

Return one JSON object per record and nothing else:

{"id": "...", "label": "Current", "probs": {"Current": 0.9, "Plan": 0.0, "Demand": 0.0, "Risk": 0.0, "Generic": 0.1, "NotAI": 0.0}, "why": "at most 25 words"}
