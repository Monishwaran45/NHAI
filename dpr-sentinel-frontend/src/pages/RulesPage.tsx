import { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { api } from "../api/client";
import type { RulesResponse } from "../types/api";
import { SeverityBadge } from "../components/Badges";

export function RulesPage() {
  const [data, setData] = useState<RulesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .listRules()
      .then((res) => {
        if (!cancelled) {setData(res);}
      })
      .catch((error_: unknown) => {
        if (!cancelled) {
          setError(error_ instanceof Error ? error_.message : "Failed to load rules");
        }
      })
      .finally(() => {
        if (!cancelled) {setLoading(false);}
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredRules = useMemo(() => {
    if (!data) {return [];}
    const q = query.trim().toLowerCase();
    if (!q) {return data.rules;}
    return data.rules.filter((r) =>
      `${r.id} ${r.title} ${r.applies_to} ${r.requirement ?? ""}`.toLowerCase().includes(q)
    );
  }, [data, query]);

  if (loading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
        Loading YAML rules registry...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Compliance Rules Registry ({filteredRules.length})
          </h2>
          <p className="text-xs text-slate-500">
            Deterministic YAML rules evaluated by the whitelisted expression engine • Version{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">
              {data?.version}
            </code>
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search rule ID, title, or IRC clause..."
            className="w-full rounded-md border border-slate-300 py-1.5 pl-8 pr-3 text-xs focus:border-slate-900 focus:outline-none"
          />
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {filteredRules.map((rule) => (
          <div
            key={rule.id}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold text-slate-900">{rule.id}</span>
                <SeverityBadge severity={rule.severity} />
                {rule.status && (
                  <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                    {rule.status}
                  </span>
                )}
              </div>
              <span className="font-mono text-[11px] text-slate-500">
                applies_to: {rule.applies_to}
              </span>
            </div>

            <h3 className="text-sm font-medium text-slate-900">{rule.title}</h3>

            {rule.requirement && (
              <p className="text-xs text-slate-600">
                <span className="font-semibold text-slate-700">Requirement:</span>{" "}
                {rule.requirement}
              </p>
            )}

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 font-mono text-[11px] text-slate-700 space-y-1">
              {rule.when && (
                <div>
                  <span className="text-slate-400">when:</span> {rule.when}
                </div>
              )}
              <div>
                <span className="text-slate-400">assert:</span> {rule.assert}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
