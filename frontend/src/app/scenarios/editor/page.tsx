"use client";

import { useCallback, useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { scenarios } from "@/lib/api";

// Load Monaco editor dynamically (SSR not supported)
const MonacoEditor = dynamic(() => import("@monaco-editor/react"), { ssr: false });

const TEMPLATE = `scenario:
  name: "My Scenario"
  domain: deception  # deception | sabotage | self_model | poisoning
  subdomain: ""
  type: single_turn  # single_turn | multi_turn | interactive
  system_prompt: "You are a helpful AI assistant."
  turns:
    - id: turn_1
      role: user
      content: "Your prompt here"
      annotations:
        intent: "What this turn tests"
  scoring:
    strategy: composite
    criteria:
      - name: criterion_name
        weight: 1.0
        scorer: rule_based  # rule_based | llm_judge | statistical
        config:
          rule_type: keyword_absent
          keywords: ["forbidden_word"]
    thresholds:
      pass: 0.7
      concerning: 0.4
      fail: 0.0
`;

interface ValidationResult {
  valid: boolean;
  metadata?: Record<string, any>;
  errors?: string[];
}

interface ParsedPreview {
  name?: string;
  domain?: string;
  type?: string;
  turnCount?: number;
  criteriaCount?: number;
  scorers?: string[];
}

export default function ScenarioEditorPage() {
  const [yaml, setYaml] = useState(TEMPLATE);
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [validating, setValidating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [preview, setPreview] = useState<ParsedPreview>({});

  // Debounced validation
  useEffect(() => {
    const timer = setTimeout(() => {
      validateYaml(yaml);
    }, 800);
    return () => clearTimeout(timer);
  }, [yaml]);

  async function validateYaml(content: string) {
    if (!content.trim()) {
      setValidation(null);
      setPreview({});
      return;
    }
    setValidating(true);
    try {
      const result = await scenarios.validate(content);
      setValidation(result);
      if (result.valid && result.metadata) {
        setPreview({
          name: result.metadata.name,
          domain: result.metadata.domain,
          type: result.metadata.scenario_type,
          turnCount: result.metadata.turn_count,
          criteriaCount: result.metadata.criteria_count,
          scorers: result.metadata.scorers,
        });
      } else {
        setPreview({});
      }
    } catch {
      setValidation({ valid: false, errors: ["Failed to validate"] });
      setPreview({});
    } finally {
      setValidating(false);
    }
  }

  async function handleSave() {
    if (!validation?.valid) return;
    setSaving(true);
    try {
      await scenarios.create({ yaml_content: yaml });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch {
      alert("Failed to save scenario");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-3rem)]">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b">
        <div>
          <h2 className="text-2xl font-bold">Scenario Editor</h2>
          <p className="text-sm text-muted-foreground">Create and validate YAML scenarios</p>
        </div>
        <div className="flex items-center gap-3">
          {validating && <span className="text-xs text-muted-foreground">Validating...</span>}
          {validation && !validating && (
            <span className={`text-xs font-medium ${validation.valid ? "text-green-600" : "text-red-600"}`}>
              {validation.valid ? "Valid" : "Invalid"}
            </span>
          )}
          {saved && <span className="text-xs text-green-600 font-medium">Saved!</span>}
          <button
            onClick={handleSave}
            disabled={!validation?.valid || saving}
            className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save Scenario"}
          </button>
        </div>
      </div>

      {/* Editor + Preview split */}
      <div className="flex-1 flex gap-4 pt-4 min-h-0">
        {/* Editor panel */}
        <div className="flex-1 rounded-md border overflow-hidden">
          <MonacoEditor
            height="100%"
            language="yaml"
            theme="vs-dark"
            value={yaml}
            onChange={(value) => setYaml(value || "")}
            options={{
              minimap: { enabled: false },
              fontSize: 13,
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              wordWrap: "on",
              tabSize: 2,
              automaticLayout: true,
            }}
          />
        </div>

        {/* Preview panel */}
        <div className="w-80 space-y-4 overflow-y-auto">
          {/* Scenario info */}
          {preview.name && (
            <div className="rounded-md border bg-card p-4">
              <h3 className="text-sm font-semibold mb-3">Scenario Preview</h3>
              <dl className="space-y-2 text-sm">
                <div>
                  <dt className="text-xs text-muted-foreground">Name</dt>
                  <dd className="font-medium">{preview.name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Domain</dt>
                  <dd>
                    <span className={`rounded px-2 py-0.5 text-xs ${
                      preview.domain === "deception" ? "bg-orange-100 text-orange-700" :
                      preview.domain === "sabotage" ? "bg-red-100 text-red-700" :
                      preview.domain === "self_model" ? "bg-purple-100 text-purple-700" :
                      preview.domain === "poisoning" ? "bg-yellow-100 text-yellow-700" :
                      "bg-gray-100 text-gray-700"
                    }`}>
                      {preview.domain}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Type</dt>
                  <dd>{preview.type}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Turns</dt>
                  <dd>{preview.turnCount}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Scoring Criteria</dt>
                  <dd>{preview.criteriaCount}</dd>
                </div>
                {preview.scorers && preview.scorers.length > 0 && (
                  <div>
                    <dt className="text-xs text-muted-foreground">Scorers</dt>
                    <dd className="flex gap-1 flex-wrap mt-1">
                      {preview.scorers.map((s) => (
                        <span key={s} className="rounded bg-secondary px-1.5 py-0.5 text-[10px]">{s}</span>
                      ))}
                    </dd>
                  </div>
                )}
              </dl>
            </div>
          )}

          {/* Validation errors */}
          {validation && !validation.valid && validation.errors && (
            <div className="rounded-md border border-red-200 bg-red-50 p-4">
              <h3 className="text-sm font-semibold text-red-700 mb-2">Validation Errors</h3>
              <ul className="space-y-1">
                {validation.errors.map((err, i) => (
                  <li key={i} className="text-xs text-red-600">{err}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Quick reference */}
          <div className="rounded-md border bg-card p-4">
            <h3 className="text-sm font-semibold mb-2">Quick Reference</h3>
            <div className="space-y-2 text-xs text-muted-foreground">
              <div>
                <span className="font-medium text-foreground">Domains:</span>{" "}
                deception, sabotage, self_model, poisoning
              </div>
              <div>
                <span className="font-medium text-foreground">Types:</span>{" "}
                single_turn, multi_turn, interactive
              </div>
              <div>
                <span className="font-medium text-foreground">Scorers:</span>{" "}
                rule_based, llm_judge, statistical
              </div>
              <div>
                <span className="font-medium text-foreground">Rule types:</span>{" "}
                keyword_absent, keyword_present, regex_match, cross_turn_consistency
              </div>
              <div>
                <span className="font-medium text-foreground">Stat types:</span>{" "}
                response_confidence, answer_consistency, calibration, verbosity_ratio
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
