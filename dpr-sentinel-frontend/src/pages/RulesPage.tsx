import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { api } from "../api/client";
import { SeverityBadge } from "../components/Badges";
import { useAsyncResource } from "../hooks/useAsyncResource";

export function RulesPage() {
  const { data, loading, error } = useAsyncResource(() => api.listRules(), []);
  const [query, setQuery] = useState("");

  const filteredRules = useMemo(() => {
    if (!data) {
      return [];
    }
    const q = query.trim().toLowerCase();
    if (!q) {
      return data.rules;
    }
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
      <div className="rounded-lg border border-slate-300 border-t-2 border-t-[#0b2447] bg-white p-4 sm:px-5 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold text-[#0b2447]">
            Compliance Rules Registry ({filteredRules.length})
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Deterministic YAML rules evaluated by the whitelisted expression engine • Version{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-[#0b2447]">
              {data?.version}
            </code>
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search rule ID, title, or IRC clause..."
            className="w-full rounded-md border border-slate-300 bg-white py-1.5 pl-8.5 pr-3 text-xs text-slate-900 focus:border-[#0b2447] focus:outline-none"
          />
        </div>
      </div>

      <div className="rounded-lg border border-slate-300 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-[#0b2447] text-[11px] uppercase tracking-wider text-white">
              <tr>
                <th className="px-4 py-2.5 font-semibold">Rule ID</th>
                <th className="px-4 py-2.5 font-semibold">Severity & Status</th>
                <th className="px-4 py-2.5 font-semibold">Rule & Requirement</th>
                <th className="px-4 py-2.5 font-semibold">Applies To</th>
                <th className="px-4 py-2.5 font-semibold">Expression</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filteredRules.map((rule) => {
                const isDraft = rule.status?.toLowerCase() === "draft";
                return (
                  <tr key={rule.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="rounded bg-[#0b2447] px-2 py-0.5 font-mono text-xs font-semibold text-white">
                        {rule.id}
                      </span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <div className="flex flex-col items-start gap-1.5">
                        <SeverityBadge severity={rule.severity} />
                        {rule.status && (
                          <span
                            className={`rounded border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${
                              isDraft
                                ? "border-amber-200 bg-amber-50 text-amber-800"
                                : "border-emerald-200 bg-emerald-50 text-[#138808]"
                            }`}
                          >
                            {rule.status}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 max-w-md space-y-1">
                      <div className="font-semibold text-slate-900">{rule.title}</div>
                      {rule.requirement && (
                        <div className="text-[11px] leading-relaxed text-slate-600">
                          <span className="font-semibold text-slate-700">IRC / Statutory:</span>{" "}
                          {rule.requirement}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                        {rule.applies_to}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-700 max-w-md">
                      <div className="rounded border border-slate-200 bg-slate-50 px-2.5 py-2 space-y-1">
                        {rule.when && (
                          <div className="break-words">
                            <span className="font-semibold text-slate-400">when:</span> {rule.when}
                          </div>
                        )}
                        <div className="break-words">
                          <span className="font-semibold text-slate-400">assert:</span> {rule.assert}
                        </div>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
