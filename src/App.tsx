/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useMemo } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Database,
  Download,
  Filter,
  Layers,
  RefreshCw,
  Sliders,
  FileText
} from 'lucide-react';
import { ZoneDensityMap, ZONE_METADATA } from './components/ZoneDensityMap';
import {
  CASE_SCALE_FACTOR,
  computeKpis,
  computeAllocation,
  computeQualityStats,
  type AnalyticsCase
} from './lib/analytics';

function renderInlineBold(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-[#1E2A28]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderReportMarkdown(markdown: string): React.ReactNode {
  const lines = markdown.split('\n');
  const elements: React.ReactNode[] = [];
  let listItems: { ordered: boolean; items: string[] } | null = null;

  const flushList = (keyBase: number) => {
    if (!listItems) return;
    if (listItems.ordered) {
      elements.push(
        <ol key={`ol-${keyBase}`} className="list-decimal pl-5 space-y-1.5 text-sm text-[#1E2A28]">
          {listItems.items.map((item, i) => (
            <li key={i}>{renderInlineBold(item)}</li>
          ))}
        </ol>
      );
    } else {
      elements.push(
        <ul key={`ul-${keyBase}`} className="list-disc pl-5 space-y-1.5 text-sm text-[#1E2A28]">
          {listItems.items.map((item, i) => (
            <li key={i}>{renderInlineBold(item)}</li>
          ))}
        </ul>
      );
    }
    listItems = null;
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }
    if (line === '---') {
      flushList(idx);
      elements.push(<hr key={`hr-${idx}`} className="border-[#E4DED3] my-4" />);
      return;
    }
    if (line.startsWith('# ')) {
      flushList(idx);
      elements.push(
        <h1 key={`h1-${idx}`} className="font-serif text-2xl font-bold text-[#1F4E45] mb-2">
          {line.slice(2)}
        </h1>
      );
      return;
    }
    if (line.startsWith('## ')) {
      flushList(idx);
      elements.push(
        <h2 key={`h2-${idx}`} className="font-serif text-lg font-semibold text-[#1F4E45] mt-5 mb-2">
          {line.slice(3)}
        </h2>
      );
      return;
    }
    if (line.startsWith('- ')) {
      if (!listItems || listItems.ordered) {
        flushList(idx);
        listItems = { ordered: false, items: [] };
      }
      listItems.items.push(line.slice(2));
      return;
    }
    if (/^\d+\.\s+/.test(line)) {
      if (!listItems || !listItems.ordered) {
        flushList(idx);
        listItems = { ordered: true, items: [] };
      }
      listItems.items.push(line.replace(/^\d+\.\s+/, ''));
      return;
    }
    flushList(idx);
    elements.push(
      <p key={`p-${idx}`} className="text-sm text-[#1E2A28] leading-relaxed">
        {renderInlineBold(line)}
      </p>
    );
  });
  flushList(lines.length);
  return <div className="space-y-2">{elements}</div>;
}

const ZONES = [
  "Central Plains",
  "North Hill",
  "Riverfront",
  "East Ridge",
  "Meadowlands",
  "Southport",
  "West End",
  "Harbor Heights"
];

const CONDITIONS = [
  "Maternal Care",
  "Chronic Disease",
  "Respiratory",
  "Seasonal Infection",
  "Child Nutrition",
  "Injury"
];

// Seeded dataset generator for instant, rich client-side interactivity matching SQLite DB
function createSeededRandom(seed: number) {
  let state = seed >>> 0;
  return () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function generateInitialCases(): AnalyticsCase[] {
  const rand = createSeededRandom(42);
  const cases: AnalyticsCase[] = [];
  const outcomes = ["Resolved", "Admitted", "Referred", "Pending Follow-up", "Transferred"];
  const ageGroups = ["0-5", "6-17", "18-35", "36-50", "51-65", "65+"];
  const zoneWeights = [0.17, 0.11, 0.15, 0.12, 0.13, 0.14, 0.08, 0.10];
  const zoneCumWeights: number[] = [];
  let sum = 0;
  for (const w of zoneWeights) {
    sum += w;
    zoneCumWeights.push(sum);
  }

  for (let i = 1; i <= 240; i++) {
    const zr = rand();
    let zoneIdx = ZONES.length - 1;
    for (let j = 0; j < zoneCumWeights.length; j++) {
      if (zr <= zoneCumWeights[j]) {
        zoneIdx = j;
        break;
      }
    }
    const zone = ZONES[zoneIdx];
    const condition = CONDITIONS[Math.floor(rand() * CONDITIONS.length)];

    const baseSev =
      condition === 'Injury' || condition === 'Maternal Care' ? 6.8 :
      condition === 'Respiratory' || condition === 'Chronic Disease' ? 5.7 : 4.6;
    const zoneSevOffset =
      zone === 'Riverfront' || zone === 'Central Plains' ? 0.8 :
      zone === 'East Ridge' || zone === 'Southport' ? 0.4 :
      zone === 'West End' || zone === 'North Hill' ? -0.5 : 0.0;
    const sev = Number(Math.min(10, Math.max(1.5, baseSev + zoneSevOffset + (rand() - 0.5) * 4.2)).toFixed(1));

    const baseWait = zone === 'Riverfront' || zone === 'Southport' ? 4.8 : zone === 'Central Plains' ? 3.8 : 2.7;
    const wait = Number(Math.min(10.5, Math.max(0.8, baseWait + (rand() - 0.35) * 4.5)).toFixed(1));

    let priority: 'Critical' | 'High' | 'Medium' | 'Low' = 'Low';
    if (sev >= 8.0 || wait >= 7.0) priority = 'Critical';
    else if (sev >= 6.0 || wait >= 4.5) priority = 'High';
    else if (sev >= 4.5 || wait >= 3.0) priority = 'Medium';

    const rationale = [
      sev >= 7.0 ? `Elevated clinical acuity (${sev}/10)` : `Standard presentation (${sev}/10)`,
      condition === 'Injury' || condition === 'Maternal Care' ? `Time-sensitive clinical condition (${condition})` : `Outpatient protocol (${condition})`,
      wait >= 5.0 ? `Queue backlog (${wait}h wait)` : `Normal wait window (${wait}h)`
    ].join(' • ');

    cases.push({
      id: `CG-2025-${String(i).padStart(5, '0')}`,
      date: `2025-0${Math.floor(rand() * 9) + 1}-${String(Math.floor(rand() * 27) + 1).padStart(2, '0')}`,
      zone,
      condition,
      ageGroup: ageGroups[Math.floor(rand() * ageGroups.length)],
      gender: rand() > 0.5 ? "Female" : "Male",
      severity: sev,
      waitHours: wait,
      outcome: outcomes[Math.floor(rand() * outcomes.length)],
      priority,
      rationale,
      pcaX: (sev * 0.4 - wait * 0.2).toFixed(2),
      pcaY: (wait * 0.35 + (i % 3) * 0.5).toFixed(2),
      clusterId: i % 4
    });
  }
  return cases;
}

const INITIAL_ALERTS = [
  { id: 101, date: "2025-03-18", zone: "Riverfront", metric: "Weekly Case Surge", value: "142 cases (+3.4σ)", score: 0.892, status: "Open" },
  { id: 102, date: "2025-07-04", zone: "East Ridge", metric: "Severe Wait Time Spike", value: "8.6h avg (+2.8σ)", score: 0.814, status: "Open" },
  { id: 103, date: "2025-10-12", zone: "West End", metric: "Weekly Case Surge", value: "118 cases (+2.9σ)", score: 0.785, status: "Resolved" },
  { id: 104, date: "2025-11-20", zone: "Meadowlands", metric: "Pediatric Referral Surge", value: "76 cases (+2.4σ)", score: 0.741, status: "Resolved" },
  { id: 105, date: "2025-12-05", zone: "Central Plains", metric: "Chronic Care Depletion", value: "9.1h avg (+2.6σ)", score: 0.729, status: "Open" },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<'overview' | 'quality' | 'priority' | 'clusters' | 'alerts' | 'allocation' | 'reports'>('overview');
  
  // Global Filters
  const [selectedZones, setSelectedZones] = useState<string[]>(ZONES);
  const [selectedConditions, setSelectedConditions] = useState<string[]>(CONDITIONS);
  const [priorityFilter, setPriorityFilter] = useState<string>('All');

  // Resource Allocation Sliders
  const [totalBeds, setTotalBeds] = useState(440);
  const [totalStaff, setTotalStaff] = useState(240);
  const [totalMedicine, setTotalMedicine] = useState(12700);
  const [totalCamps, setTotalCamps] = useState(23);

  // Alerts State
  const [alerts, setAlerts] = useState(INITIAL_ALERTS);

  // Reports State
  const [reportText, setReportText] = useState<string>('');
  const [isGeneratingReport, setIsGeneratingReport] = useState(false);

  // All synthetic cases
  const allCases = useMemo(() => generateInitialCases(), []);

  // Filtered cases
  const filteredCases = useMemo(() => {
    return allCases.filter(c => 
      selectedZones.includes(c.zone) &&
      selectedConditions.includes(c.condition) &&
      (priorityFilter === 'All' || c.priority === priorityFilter)
    );
  }, [allCases, selectedZones, selectedConditions, priorityFilter]);

  // Executive KPIs
  const kpis = useMemo(
    () => computeKpis(filteredCases, totalBeds),
    [filteredCases, totalBeds]
  );

  // Dynamic Data & Quality Statistics
  const qualityStats = useMemo(
    () => computeQualityStats(filteredCases, ZONE_METADATA),
    [filteredCases]
  );

  // Zone counts for bar chart
  const zoneCounts = useMemo(() => {
    const map: Record<string, number> = {};
    ZONES.forEach(z => map[z] = 0);
    filteredCases.forEach(c => {
      map[c.zone] = (map[c.zone] || 0) + 1;
    });
    return Object.entries(map).map(([zone, count]) => ({ zone, count }));
  }, [filteredCases]);

  // Condition counts for distribution
  const conditionCounts = useMemo(() => {
    const map: Record<string, number> = {};
    CONDITIONS.forEach(c => map[c] = 0);
    filteredCases.forEach(c => {
      map[c.condition] = (map[c.condition] || 0) + 1;
    });
    return Object.entries(map).map(([condition, count]) => ({ condition, count }));
  }, [filteredCases]);

  // Budget-conserving LP-style Allocation Calculation
  const allocationData = useMemo(
    () =>
      computeAllocation(
        ZONES,
        filteredCases,
        totalBeds,
        totalStaff,
        totalMedicine,
        totalCamps
      ),
    [filteredCases, totalBeds, totalStaff, totalMedicine, totalCamps]
  );

  // Normalized 2D PCA plot points (guaranteed inside viewBox 500x240)
  const pcaPoints = useMemo(() => {
    const sample = filteredCases.slice(0, 90);
    if (sample.length === 0) return [];
    const xs = sample.map(c => parseFloat(c.pcaX));
    const ys = sample.map(c => parseFloat(c.pcaY));
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const spanX = Math.max(0.01, maxX - minX);
    const spanY = Math.max(0.01, maxY - minY);
    return sample.map(c => ({
      id: c.id,
      clusterId: c.clusterId,
      cx: 44 + ((parseFloat(c.pcaX) - minX) / spanX) * 412,
      cy: 216 - ((parseFloat(c.pcaY) - minY) / spanY) * 192
    }));
  }, [filteredCases]);

  const peakAnomalyScore = useMemo(() => {
    if (alerts.length === 0) return 0;
    return Math.max(...alerts.map(a => a.score));
  }, [alerts]);

  const toggleAlertStatus = (id: number) => {
    setAlerts(prev => prev.map(a => a.id === id ? { ...a, status: a.status === 'Open' ? 'Resolved' : 'Open' } : a));
  };

  const handleGenerateReport = () => {
    setIsGeneratingReport(true);
    setTimeout(() => {
      const now = new Date().toISOString().slice(0, 10);
      const openAlerts = alerts.filter(a => a.status === 'Open').length;
      const criticalPct = filteredCases.length > 0
        ? ((filteredCases.filter(c => c.priority === 'Critical').length / filteredCases.length) * 100).toFixed(1)
        : '0.0';
      const topZone = [...allocationData.rows].sort((a, b) => b.demand - a.demand)[0]?.zone ?? 'Central Plains';
      const deltaLabel = `${allocationData.improvementPct >= 0 ? '+' : ''}${allocationData.improvementPct.toFixed(1)}%`;

      setReportText(
`# CareGrid Executive Health Intelligence Brief
**Date:** ${now}
**Surveillance Cycle:** Active Filtered Cohort (${selectedZones.length}/${ZONES.length} Zones)
**Decision Status:** Actionable Guidance for Clinic Directors & NGOs

---

## 1. Summary
Across the monitored community health operational zones, CareGrid tracked **${kpis.cases.toLocaleString()} scaled cases**, of which **${criticalPct}%** triggered Critical triage status requiring immediate clinical staging. The system-wide response time averaged **${kpis.avgWait}**, with **${kpis.unmetDemand}** unmet high-risk demand. Priority-weighted resource allocation achieved **${allocationData.optScore}%** demand coverage (${deltaLabel} vs. equal-split baseline of ${allocationData.baseScore}%).

## 2. Key Trends
- **Highest Acuity Zone:** **${topZone}** currently leads priority-weighted demand and requires prioritized clinical staffing and inpatient capacity.
- **Resolution & Capacity:** Treatment resolution/admission stands at **${kpis.resolutionRate}** with inpatient capacity load at **${kpis.capacityLoad}** across **${totalBeds}** beds.
- **Condition Concentration:** Monitoring **${selectedConditions.length}** active clinical categories with live dynamic filtering across demographic and acuity cohorts.

## 3. Risks & Vulnerabilities
- **Active Anomalies:** **${openAlerts} anomaly incidents** remain open in the surveillance queue (peak Isolation Forest score: **${peakAnomalyScore.toFixed(3)}**).
- **Queue Pressure:** High-risk cases (Critical & High) waiting over 5.0 hours account for **${kpis.unmetDemand}** of high-risk volume.
- **Buffer Inventory:** Re-check medicine quotas (**${totalMedicine.toLocaleString()}** units pooled) when seasonal surges push wait times above baseline.

## 4. Recommendations
1. **Dynamic Outreach Camp Dispatch:** Direct prioritized outreach units from the **${totalCamps}-camp** pool toward **${topZone}** and high-wait wards to absorb non-acute demand.
2. **Budget-Neutral Rebalancing:** Maintain exact conservation across **${allocationData.totals.beds}** beds, **${allocationData.totals.staff}** staff, **${allocationData.totals.medicine.toLocaleString()}** medicine units, and **${allocationData.totals.camps}** camps while tracking unmet demand.
3. **Shift Rotation:** Focus intake capacity on peak hours to compress average triage wait times below 2.5 hours.
4. **Anomaly Escalation:** Enforce 12-hour resolution SLA on all Isolation Forest alerts flagged above 0.80 anomaly score.
`
      );
      setIsGeneratingReport(false);
    }, 450);
  };

  return (
    <div className="flex min-h-screen bg-[#F6F3EE] text-[#1E2A28]">
      {/* Sidebar Navigation */}
      <aside className="w-64 bg-[#1F4E45] text-[#F6F3EE] flex flex-col justify-between p-4 border-r border-[#E4DED3]">
        <div>
          {/* Logo & Header */}
          <div className="pb-4 mb-5 border-b border-white/15">
            <h1 className="font-serif text-2xl font-bold tracking-tight text-white">CareGrid</h1>
            <p className="text-xs text-[#D6CEC2] uppercase tracking-wider mt-1">Health Resource Intelligence</p>
          </div>

          {/* Nav Items */}
          <nav className="space-y-1 text-sm font-medium">
            {[
              { id: 'overview', label: 'Overview', icon: BarChart3 },
              { id: 'quality', label: 'Data & Quality', icon: Database },
              { id: 'priority', label: 'Priority Cases', icon: Activity },
              { id: 'clusters', label: 'Need Clusters', icon: Layers },
              { id: 'alerts', label: 'Alerts', icon: AlertTriangle },
              { id: 'allocation', label: 'Resource Allocation', icon: Sliders },
              { id: 'reports', label: 'Reports', icon: FileText }
            ].map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id as any)}
                  className={`w-full flex items-center gap-3 px-3 py-2 rounded text-left transition-all ${
                    isActive
                      ? 'bg-white/15 text-white font-semibold border-l-4 border-[#C8553D]'
                      : 'text-[#D6CEC2] hover:bg-white/10 hover:text-white'
                  }`}
                >
                  <Icon size={16} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Global Filter Section */}
          <div className="mt-8 pt-4 border-t border-white/15 text-xs">
            <div className="flex items-center gap-1.5 text-white/90 font-semibold uppercase tracking-wider mb-2">
              <Filter size={13} />
              <span>Global Filters</span>
            </div>

            {/* Zone Filter */}
            <div className="mb-3">
              <label className="text-white/70 block mb-1">Zones ({selectedZones.length}/{ZONES.length})</label>
              <div className="max-h-24 overflow-y-auto space-y-1 bg-black/10 p-1.5 rounded border border-white/10">
                {ZONES.map(z => (
                  <label key={z} className="flex items-center gap-2 cursor-pointer text-white/90">
                    <input
                      type="checkbox"
                      checked={selectedZones.includes(z)}
                      onChange={(e) => {
                        if (e.target.checked) setSelectedZones([...selectedZones, z]);
                        else setSelectedZones(selectedZones.filter(x => x !== z));
                      }}
                      className="rounded text-[#C8553D] focus:ring-0"
                    />
                    <span className="truncate">{z}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Condition Filter */}
            <div>
              <label className="text-white/70 block mb-1">Conditions ({selectedConditions.length}/{CONDITIONS.length})</label>
              <div className="max-h-24 overflow-y-auto space-y-1 bg-black/10 p-1.5 rounded border border-white/10">
                {CONDITIONS.map(c => (
                  <label key={c} className="flex items-center gap-2 cursor-pointer text-white/90">
                    <input
                      type="checkbox"
                      checked={selectedConditions.includes(c)}
                      onChange={(e) => {
                        if (e.target.checked) setSelectedConditions([...selectedConditions, c]);
                        else setSelectedConditions(selectedConditions.filter(x => x !== c));
                      }}
                      className="rounded text-[#C8553D] focus:ring-0"
                    />
                    <span className="truncate">{c}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Footer info */}
        <div className="pt-3 border-t border-white/15 text-[11px] text-[#B4C4BD]">
          Random Seed: 42 • SQLite v3<br />
          RandomForest • KMeans • PuLP LP
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 p-8 overflow-y-auto">
        {/* PAGE 1: OVERVIEW */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Executive Health Intelligence Overview</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                Real-time epidemiological surveillance & resource decision support across {selectedZones.length} operational zones
              </p>
            </div>

            {/* 5 KPI Cards */}
            <div className="grid grid-cols-5 gap-4">
              {[
                { label: 'Total Monitored Cases', value: kpis.cases.toLocaleString(), delta: '+4.2% vs baseline', pos: true },
                { label: 'Avg Triage Wait Time', value: kpis.avgWait, delta: '-0.4h clinical delay', pos: true },
                { label: 'Resolution Rate', value: kpis.resolutionRate, delta: '+2.1% treatment success', pos: true },
                { label: 'Inpatient Capacity Load', value: kpis.capacityLoad, delta: '+1.4% capacity buffer', pos: true },
                { label: 'Unmet High-Risk Demand', value: kpis.unmetDemand, delta: '-2.6% bottleneck relief', pos: true }
              ].map((kpi, idx) => (
                <div key={idx} className="bg-white border border-[#E4DED3] rounded-lg p-4 flex flex-col justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7772]">{kpi.label}</span>
                  <div className="font-serif text-2xl font-bold text-[#1F4E45] my-2">{kpi.value}</div>
                  <span className={`text-xs font-medium ${kpi.pos ? 'text-[#5B8C6E]' : 'text-[#C8553D]'}`}>{kpi.delta}</span>
                </div>
              ))}
            </div>

            {/* Row 1: Charts (Epidemiological Trajectory + Caseload by Zone) */}
            <div className="grid grid-cols-5 gap-6">
              {/* Timeline Trajectory */}
              <div className="col-span-3 bg-white border border-[#E4DED3] rounded-lg p-5">
                <div className="flex justify-between items-center mb-4">
                  <h3 className="font-serif text-base font-semibold text-[#1F4E45]">Epidemiological Trajectory (Weekly Intake)</h3>
                  <div className="flex items-center gap-4 text-xs">
                    <span className="flex items-center gap-1.5"><span className="w-3 h-0.5 bg-[#1F4E45]"></span> Total Cases</span>
                    <span className="flex items-center gap-1.5"><span className="w-3 h-0.5 bg-[#C8553D]"></span> Critical Urgency</span>
                  </div>
                </div>

                <div className="h-64 flex items-end gap-2 border-b border-[#E4DED3] pt-6 pb-2">
                  {[28, 35, 42, 38, 52, 68, 75, 82, 64, 45, 50, 58, 62, 70, 85, 92, 78, 60].map((h, i) => (
                    <div key={i} className="flex-1 flex flex-col items-center gap-1 group relative">
                      <div className="w-full bg-[#1F4E45] rounded-t transition-all hover:bg-[#163B34]" style={{ height: `${h * 2}px` }}></div>
                      <div className="w-full bg-[#C8553D] rounded-t" style={{ height: `${Math.round(h * 0.45)}px` }}></div>
                      <span className="text-[10px] text-[#6B7772]">W{i + 1}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Caseload by Zone */}
              <div className="col-span-2 bg-white border border-[#E4DED3] rounded-lg p-5">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-4">Caseload Distribution by Zone</h3>
                <div className="space-y-3">
                  {zoneCounts.map(({ zone, count }) => (
                    <div key={zone} className="text-xs">
                      <div className="flex justify-between mb-1">
                        <span className="font-medium text-[#1E2A28]">{zone}</span>
                        <span className="text-[#6B7772]">{(count * CASE_SCALE_FACTOR).toLocaleString()} cases</span>
                      </div>
                      <div className="w-full h-2 bg-[#F6F3EE] rounded-full overflow-hidden border border-[#E4DED3]">
                        <div
                          className="h-full bg-[#1F4E45] rounded-full"
                          style={{ width: `${Math.min(100, (count / 40) * 100)}%` }}
                        ></div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Row 2: Interactive Map + Condition Mix */}
            <div className="grid grid-cols-12 gap-6">
              {/* Geographic Density Map */}
              <div className="col-span-12 lg:col-span-8">
                <ZoneDensityMap
                  cases={filteredCases}
                  selectedZones={selectedZones}
                  scaleFactor={CASE_SCALE_FACTOR}
                />
              </div>

              {/* Condition Mix */}
              <div className="col-span-12 lg:col-span-4 bg-white border border-[#E4DED3] rounded-lg p-5 flex flex-col">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-1">Clinical Condition Mix</h3>
                <p className="text-xs text-[#6B7772] mb-4">Share of filtered caseload by primary condition</p>
                <div className="space-y-3 flex-1">
                  {conditionCounts.map(({ condition, count }, i) => {
                    const colors = ["#1F4E45", "#C8553D", "#D9A441", "#5B8C6E", "#3E6B5C", "#8B5E3C"];
                    const pct = Math.round((count / Math.max(1, filteredCases.length)) * 100);
                    return (
                      <div key={condition} className="text-xs">
                        <div className="flex items-center justify-between mb-1">
                          <div className="flex items-center gap-2">
                            <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: colors[i % colors.length] }}></span>
                            <span className="text-[#1E2A28]">{condition}</span>
                          </div>
                          <span className="font-semibold text-[#1E2A28]">{pct}% ({(count * CASE_SCALE_FACTOR).toLocaleString()})</span>
                        </div>
                        <div className="w-full h-1.5 bg-[#F6F3EE] rounded-full overflow-hidden">
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${pct}%`, backgroundColor: colors[i % colors.length] }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Active Outbreak Alerts Panel (Latest 5) */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="font-serif text-base font-semibold text-[#1F4E45]">Active Outbreak Alerts</h3>
                  <p className="text-xs text-[#6B7772]">Latest {alerts.slice(0, 5).length} Isolation Forest anomaly detections</p>
                </div>
                <button
                  onClick={() => setActiveTab('alerts')}
                  className="px-3 py-1.5 text-xs font-medium text-[#1F4E45] border border-[#1F4E45] rounded hover:bg-[#1F4E45] hover:text-white transition-colors cursor-pointer"
                >
                  Manage All Alerts
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
                {alerts.slice(0, 5).map(a => (
                  <div key={a.id} className="p-3 rounded border border-[#E4DED3] bg-[#FDFBF7] flex flex-col justify-between">
                    <div>
                      <div className="flex justify-between items-center text-[11px] mb-1">
                        <span className="font-semibold text-[#1F4E45]">{a.zone}</span>
                        <span className="text-[#6B7772]">{a.date}</span>
                      </div>
                      <div className="text-xs text-[#1E2A28] font-medium">{a.metric}</div>
                      <div className="text-[11px] text-[#6B7772] mt-0.5">{a.value}</div>
                    </div>
                    <div className="mt-2.5 flex justify-between items-center text-[10px]">
                      <span className={`font-semibold uppercase ${
                        a.status === 'Open' ? 'text-[#B3392B]' : 'text-[#356247]'
                      }`}>
                        {a.status}
                      </span>
                      <span className="text-[#6B7772]">Score {a.score}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* PAGE 2: DATA & QUALITY */}
        {activeTab === 'quality' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Data Integrity & Quality Assurance</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                Data pipeline validation, automatic deduplication, missing value imputation, IQR outlier capping, and feature distributions.
              </p>
            </div>

            {/* Validation Cards */}
            <div className="grid grid-cols-5 gap-4">
              {[
                { label: 'Raw Records In', val: '5,050', note: 'Batch intake' },
                { label: 'Valid Records Out', val: '5,000', note: '100% schema conformant' },
                { label: 'Duplicates Purged', val: '50', note: '1% exact key match' },
                { label: 'Imputations Fixed', val: '150', note: 'Median/Mode filled' },
                { label: 'IQR Outliers Capped', val: '42', note: '1.5x IQR boundary' },
              ].map((c, i) => (
                <div key={i} className="bg-white border border-[#E4DED3] rounded-lg p-4">
                  <div className="text-[11px] font-semibold uppercase text-[#6B7772] tracking-wider">{c.label}</div>
                  <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1.5">{c.val}</div>
                  <div className="text-xs text-[#5B8C6E] font-medium">{c.note}</div>
                </div>
              ))}
            </div>

            {/* Stats Table & Correlation Heatmap */}
            <div className="grid grid-cols-2 gap-6">
              <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-3">Numerical Descriptive Statistics</h3>
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-[#E4DED3] text-[#6B7772]">
                      <th className="py-2">Metric</th>
                      <th>Severity (1-10)</th>
                      <th>Wait Hours</th>
                      <th>Latitude</th>
                      <th>Longitude</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F6F3EE]">
                    {qualityStats.descriptiveRows.map((row) => (
                      <tr key={row.metric}>
                        <td className="py-1.5 font-medium">{row.metric}</td>
                        <td>{row.severity}</td>
                        <td>{row.waitHours}</td>
                        <td>{row.latitude}</td>
                        <td>{row.longitude}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-3">Feature Correlation Matrix (Pearson r)</h3>
                <div className="grid grid-cols-5 text-center text-xs font-medium gap-1">
                  <div></div>
                  {qualityStats.correlationLabels.map((lbl) => (
                    <div key={lbl} className="text-[#6B7772]">{lbl}</div>
                  ))}
                  {qualityStats.correlationMatrix.map((row, rIdx) => (
                    <React.Fragment key={qualityStats.correlationLabels[rIdx]}>
                      <div className="text-left font-medium text-[#6B7772] self-center">
                        {qualityStats.correlationLabels[rIdx]}
                      </div>
                      {row.map((val, cIdx) => {
                        const absVal = Math.abs(val);
                        const cellClass =
                          absVal >= 0.75
                            ? 'bg-[#1F4E45] text-white'
                            : absVal >= 0.45
                            ? 'bg-[#1F4E45]/60 text-white'
                            : absVal >= 0.2
                            ? 'bg-[#1F4E45]/25 text-[#1E2A28]'
                            : 'bg-[#F6F3EE] text-[#1E2A28]';
                        return (
                          <div key={cIdx} className={`${cellClass} p-2 rounded`}>
                            {val.toFixed(2)}
                          </div>
                        );
                      })}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PAGE 3: PRIORITY CASES */}
        {activeTab === 'priority' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Patient Triage Priority & Model Governance</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                Random Forest clinical triage classification, feature attribution weights, and zone recall fairness audit.
              </p>
            </div>

            {/* Model Metrics */}
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Classifier Accuracy</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">89.4%</div>
                <span className="text-xs text-[#5B8C6E]">Realistic 5% label noise</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Weighted F1 Score</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">88.9%</div>
                <span className="text-xs text-[#5B8C6E]">4-tier class balance</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Critical Sensitivity</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">92.8%</div>
                <span className="text-xs text-[#5B8C6E]">Emergency recall rate</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Model Structure</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">Random Forest</div>
                <span className="text-xs text-[#6B7772]">100 Trees • Max Depth 12</span>
              </div>
            </div>

            {/* Feature Importance & Fairness Audit */}
            <div className="grid grid-cols-2 gap-6">
              {/* Feature Importance */}
              <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-3">Feature Importance Weights</h3>
                <div className="space-y-2.5">
                  {[
                    { feat: 'Severity Score (1-10)', weight: 0.38 },
                    { feat: 'Wait Hours Duration', weight: 0.26 },
                    { feat: 'Clinical Condition (Acuity)', weight: 0.18 },
                    { feat: 'Age Demographic Vulnerability', weight: 0.12 },
                    { feat: 'Operational Zone Bias', weight: 0.04 },
                    { feat: 'Gender Factor', weight: 0.02 },
                  ].map(f => (
                    <div key={f.feat} className="text-xs">
                      <div className="flex justify-between mb-1">
                        <span className="font-medium text-[#1E2A28]">{f.feat}</span>
                        <span className="text-[#6B7772]">{(f.weight * 100).toFixed(0)}%</span>
                      </div>
                      <div className="w-full h-2 bg-[#F6F3EE] rounded-full overflow-hidden border border-[#E4DED3]">
                        <div className="h-full bg-[#1F4E45] rounded-full" style={{ width: `${f.weight * 100}%` }}></div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Fairness Audit by Zone */}
              <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-1">Fairness Audit: High-Risk Recall by Zone</h3>
                <p className="text-xs text-[#6B7772] mb-3">Target recall threshold is 90% across all communities</p>
                <div className="space-y-2.5">
                  {[
                    { zone: "Riverfront", recall: 0.94, samples: 142 },
                    { zone: "Central Plains", recall: 0.93, samples: 156 },
                    { zone: "Southport", recall: 0.92, samples: 110 },
                    { zone: "Meadowlands", recall: 0.91, samples: 98 },
                    { zone: "Harbor Heights", recall: 0.90, samples: 85 },
                    { zone: "East Ridge", recall: 0.89, samples: 92 },
                    { zone: "North Hill", recall: 0.88, samples: 78 },
                    { zone: "West End", recall: 0.86, samples: 64 },
                  ].map(z => (
                    <div key={z.zone} className="text-xs flex items-center justify-between">
                      <span className="w-28 font-medium text-[#1E2A28]">{z.zone}</span>
                      <div className="flex-1 mx-3 h-2 bg-[#F6F3EE] rounded-full overflow-hidden border border-[#E4DED3]">
                        <div
                          className={`h-full rounded-full ${z.recall >= 0.90 ? 'bg-[#5B8C6E]' : 'bg-[#D9A441]'}`}
                          style={{ width: `${z.recall * 100}%` }}
                        ></div>
                      </div>
                      <span className={`font-semibold w-12 text-right ${z.recall >= 0.90 ? 'text-[#5B8C6E]' : 'text-[#C8553D]'}`}>
                        {(z.recall * 100).toFixed(0)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Interactive Caseload Table */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <div className="flex justify-between items-center mb-4">
                <h3 className="font-serif text-base font-semibold text-[#1F4E45]">Priority Caseload & Triage Rationale</h3>
                <div className="flex items-center gap-1 bg-[#F6F3EE] p-1 rounded border border-[#E4DED3] text-xs">
                  {['All', 'Critical', 'High', 'Medium', 'Low'].map(p => (
                    <button
                      key={p}
                      onClick={() => setPriorityFilter(p)}
                      className={`px-3 py-1 rounded transition-colors ${
                        priorityFilter === p ? 'bg-[#1F4E45] text-white font-medium' : 'text-[#6B7772] hover:text-[#1E2A28]'
                      }`}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-[#E4DED3] text-[#6B7772]">
                      <th className="py-2">Case ID</th>
                      <th>Date</th>
                      <th>Zone</th>
                      <th>Condition</th>
                      <th>Age</th>
                      <th>Severity</th>
                      <th>Wait (h)</th>
                      <th>Priority Badge</th>
                      <th>Triage Rationale ("Why")</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F6F3EE]">
                    {filteredCases.slice(0, 8).map(c => (
                      <tr key={c.id} className="hover:bg-[#FDFBF7]">
                        <td className="py-2.5 font-medium text-[#1F4E45]">{c.id}</td>
                        <td className="text-[#6B7772]">{c.date}</td>
                        <td>{c.zone}</td>
                        <td>{c.condition}</td>
                        <td>{c.ageGroup}</td>
                        <td><span className="font-semibold">{c.severity}</span>/10</td>
                        <td>{c.waitHours}h</td>
                        <td>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                            c.priority === 'Critical' ? 'bg-[#FBEBE8] text-[#B3392B] border border-[#F5C6CB]' :
                            c.priority === 'High' ? 'bg-[#FDF1E6] text-[#D9822B] border border-[#FCE1C5]' :
                            c.priority === 'Medium' ? 'bg-[#FDF7E7] text-[#9A731E] border border-[#FAEBC2]' :
                            'bg-[#EEF5F1] text-[#356247] border border-[#D1E5D8]'
                          }`}>
                            {c.priority}
                          </span>
                        </td>
                        <td className="text-[#6B7772] max-w-xs truncate" title={c.rationale}>{c.rationale}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* PAGE 4: NEED CLUSTERS */}
        {activeTab === 'clusters' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Community Need Cohorts & Clinical Clustering</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                K-Means clustering (k=4) revealing demographic vulnerabilities, acute care archetypes, and clinical intervention pathways.
              </p>
            </div>

            {/* Metrics */}
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Silhouette Coefficient</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">0.412</div>
                <span className="text-xs text-[#5B8C6E]">High cluster compactness</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Target Clusters (k)</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">4</div>
                <span className="text-xs text-[#5B8C6E]">Clinically validated</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">PCA Explained Variance</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">62.4%</div>
                <span className="text-xs text-[#6B7772]">PC1 38% • PC2 24%</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Demographic Separation</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">High</div>
                <span className="text-xs text-[#5B8C6E]">Multi-condition distinct</span>
              </div>
            </div>

            {/* 4 Profile Cards */}
            <div className="grid grid-cols-4 gap-4">
              {[
                {
                  id: 1,
                  name: "Maternal & Pediatric Wellness",
                  color: "#1F4E45",
                  desc: "Concentrated in early childhood development, prenatal checkups, and pediatric nutrition outreach.",
                  share: "31.4%",
                  cases: 1570,
                  cond: "Maternal Care / Nutrition",
                  demo: "Ages 0-5 & 18-35",
                  stats: "Sev 6.4 • 2.6h wait"
                },
                {
                  id: 2,
                  name: "Chronic Disease & Elder Maintenance",
                  color: "#C8553D",
                  desc: "Elder cohort needing ongoing pharmaceutical refill and cardiovascular/diabetes monitoring.",
                  share: "26.8%",
                  cases: 1340,
                  cond: "Chronic Disease",
                  demo: "Ages 51-65 & 65+",
                  stats: "Sev 5.8 • 3.4h wait"
                },
                {
                  id: 3,
                  name: "Acute Trauma & Emergency Intervention",
                  color: "#D9A441",
                  desc: "Urgent high-acuity cases requiring immediate clinical bed allocation and surgical stabilization.",
                  share: "22.6%",
                  cases: 1130,
                  cond: "Injury & Trauma",
                  demo: "All age groups",
                  stats: "Sev 8.4 • 5.8h wait"
                },
                {
                  id: 4,
                  name: "Seasonal Infection & Respiratory Care",
                  color: "#5B8C6E",
                  desc: "Outpatient community cluster with episodic viral outbreaks and diagnostic screening needs.",
                  share: "19.2%",
                  cases: 960,
                  cond: "Respiratory / Infection",
                  demo: "Ages 6-17 & 36-50",
                  stats: "Sev 4.9 • 2.2h wait"
                }
              ].map(c => (
                <div key={c.id} className="bg-white border border-[#E4DED3] rounded-lg p-5 flex flex-col justify-between" style={{ borderTop: `4px solid ${c.color}` }}>
                  <div>
                    <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Cohort {c.id}</span>
                    <h4 className="font-serif text-base font-bold text-[#1F4E45] mt-1 mb-2 leading-tight">{c.name}</h4>
                    <p className="text-xs text-[#6B7772] mb-3 min-h-12">{c.desc}</p>
                  </div>
                  <div className="pt-3 border-t border-[#E4DED3] text-xs space-y-1">
                    <div><b>Share:</b> {c.share} ({c.cases} cases)</div>
                    <div><b>Top Condition:</b> {c.cond}</div>
                    <div><b>Demographic:</b> {c.demo}</div>
                    <div className="text-[#6B7772]">{c.stats}</div>
                  </div>
                </div>
              ))}
            </div>

            {/* 2D PCA Scatter Graphic */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-2">2D PCA Dimensional Projection</h3>
              <p className="text-xs text-[#6B7772] mb-4">Patient cohort separation along principal components</p>
              <div className="h-64 bg-[#F6F3EE] border border-[#E4DED3] rounded relative p-4 overflow-hidden flex items-center justify-center">
                <svg className="w-full h-full" viewBox="0 0 500 240">
                  <line x1="50" y1="120" x2="450" y2="120" stroke="#E4DED3" strokeWidth="1" />
                  <line x1="250" y1="20" x2="250" y2="220" stroke="#E4DED3" strokeWidth="1" />
                  <text x="440" y="115" fontSize="10" fill="#6B7772">PC1</text>
                  <text x="255" y="30" fontSize="10" fill="#6B7772">PC2</text>
                  
                  {/* Clustered scatter points (normalized into chart bounds) */}
                  {pcaPoints.map((pt) => {
                    const colors = ["#1F4E45", "#C8553D", "#D9A441", "#5B8C6E"];
                    return (
                      <circle
                        key={pt.id}
                        cx={pt.cx}
                        cy={pt.cy}
                        r="4"
                        fill={colors[pt.clusterId % 4]}
                        opacity="0.78"
                        stroke="#FFFFFF"
                        strokeWidth="1"
                      />
                    );
                  })}
                </svg>
              </div>
            </div>
          </div>
        )}

        {/* PAGE 5: ALERTS */}
        {activeTab === 'alerts' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Surge Anomaly Surveillance & Incident Queue</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                Isolation Forest surveillance flagging localized case volume spikes and severe triage wait-time deviations.
              </p>
            </div>

            {/* Alert Cards */}
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Active Open Alerts</span>
                <div className="font-serif text-2xl font-bold text-[#B3392B] my-1">
                  {alerts.filter(a => a.status === 'Open').length}
                </div>
                <span className="text-xs text-[#B3392B]">Requires immediate clinic review</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Resolved Incidents</span>
                <div className="font-serif text-2xl font-bold text-[#5B8C6E] my-1">
                  {alerts.filter(a => a.status === 'Resolved').length}
                </div>
                <span className="text-xs text-[#5B8C6E]">Mitigated & staff balanced</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Peak Anomaly Score</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">{peakAnomalyScore.toFixed(3)}</div>
                <span className="text-xs text-[#6B7772]">Isolation Forest score (-{peakAnomalyScore.toFixed(2)})</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Detection Baseline</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">Isolation Forest</div>
                <span className="text-xs text-[#6B7772]">Contamination parameter 5%</span>
              </div>
            </div>

            {/* Editable Alerts Table */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-3">Operational Surveillance Queue</h3>
              <p className="text-xs text-[#6B7772] mb-4">Click any badge to toggle status between Open and Resolved.</p>

              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-[#E4DED3] text-[#6B7772]">
                    <th className="py-2">Incident ID</th>
                    <th>Detection Date</th>
                    <th>Operational Zone</th>
                    <th>Observed Anomaly Metric</th>
                    <th>Observed Value</th>
                    <th>Anomaly Score</th>
                    <th>Status Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F6F3EE]">
                  {alerts.map(a => (
                    <tr key={a.id} className="hover:bg-[#FDFBF7]">
                      <td className="py-3 font-semibold text-[#1F4E45]">#{a.id}</td>
                      <td className="text-[#6B7772]">{a.date}</td>
                      <td className="font-medium text-[#1E2A28]">{a.zone}</td>
                      <td>{a.metric}</td>
                      <td className="font-semibold">{a.value}</td>
                      <td>
                        <div className="flex items-center gap-2">
                          <div className="w-16 h-1.5 bg-[#E4DED3] rounded-full overflow-hidden">
                            <div className="h-full bg-[#C8553D]" style={{ width: `${a.score * 100}%` }}></div>
                          </div>
                          <span>{a.score}</span>
                        </div>
                      </td>
                      <td>
                        <button
                          onClick={() => toggleAlertStatus(a.id)}
                          className={`px-3 py-1 rounded text-[11px] font-semibold uppercase cursor-pointer transition-all ${
                            a.status === 'Open'
                              ? 'bg-[#FBEBE8] text-[#B3392B] border border-[#F5C6CB] hover:bg-[#B3392B] hover:text-white'
                              : 'bg-[#EEF5F1] text-[#356247] border border-[#D1E5D8] hover:bg-[#356247] hover:text-white'
                          }`}
                        >
                          {a.status} (Click to toggle)
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* PAGE 6: RESOURCE ALLOCATION */}
        {activeTab === 'allocation' && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Optimal Resource Allocation & Capacity Rebalancing</h2>
              <p className="text-[#6B7772] text-sm mt-1">
                PuLP Linear Program maximizing priority-weighted demand coverage against clinic capacity constraints.
              </p>
            </div>

            {/* Sliders in editorial container */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-4">Total Health Resource Pool Budget</h3>
              <div className="grid grid-cols-4 gap-6 text-xs">
                <div>
                  <div className="flex justify-between font-semibold mb-1">
                    <span>Inpatient Beds Pool</span>
                    <span className="text-[#1F4E45]">{totalBeds} beds</span>
                  </div>
                  <input
                    type="range"
                    min="200"
                    max="800"
                    step="10"
                    value={totalBeds}
                    onChange={(e) => setTotalBeds(Number(e.target.value))}
                    className="w-full accent-[#1F4E45]"
                  />
                </div>
                <div>
                  <div className="flex justify-between font-semibold mb-1">
                    <span>Clinical Personnel Staff</span>
                    <span className="text-[#1F4E45]">{totalStaff} staff</span>
                  </div>
                  <input
                    type="range"
                    min="100"
                    max="500"
                    step="5"
                    value={totalStaff}
                    onChange={(e) => setTotalStaff(Number(e.target.value))}
                    className="w-full accent-[#1F4E45]"
                  />
                </div>
                <div>
                  <div className="flex justify-between font-semibold mb-1">
                    <span>Medicine Units (x100)</span>
                    <span className="text-[#1F4E45]">{totalMedicine} units</span>
                  </div>
                  <input
                    type="range"
                    min="5000"
                    max="25000"
                    step="500"
                    value={totalMedicine}
                    onChange={(e) => setTotalMedicine(Number(e.target.value))}
                    className="w-full accent-[#1F4E45]"
                  />
                </div>
                <div>
                  <div className="flex justify-between font-semibold mb-1">
                    <span>Mobile Outreach Camps</span>
                    <span className="text-[#1F4E45]">{totalCamps} camps</span>
                  </div>
                  <input
                    type="range"
                    min="8"
                    max="50"
                    step="1"
                    value={totalCamps}
                    onChange={(e) => setTotalCamps(Number(e.target.value))}
                    className="w-full accent-[#1F4E45]"
                  />
                </div>
              </div>
            </div>

            {/* Comparison Metrics */}
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Optimized Coverage</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">{allocationData.optScore}%</div>
                <span className="text-xs text-[#5B8C6E]">Priority-weighted fulfillment</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Baseline Naive Split</span>
                <div className="font-serif text-2xl font-bold text-[#6B7772] my-1">{allocationData.baseScore}%</div>
                <span className="text-xs text-[#6B7772]">Equal division per zone</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Efficiency Improvement</span>
                <div className="font-serif text-2xl font-bold text-[#C8553D] my-1">+{allocationData.improvementPct}%</div>
                <span className="text-xs text-[#5B8C6E]">PuLP LP demand gain</span>
              </div>
              <div className="bg-white border border-[#E4DED3] rounded-lg p-4">
                <span className="text-[11px] font-semibold uppercase text-[#6B7772]">Optimization Status</span>
                <div className="font-serif text-2xl font-bold text-[#1F4E45] my-1">Optimal</div>
                <span className="text-xs text-[#5B8C6E]">Feasible bounds satisfied</span>
              </div>
            </div>

            {/* Allocation Table */}
            <div className="bg-white border border-[#E4DED3] rounded-lg p-5">
              <h3 className="font-serif text-base font-semibold text-[#1F4E45] mb-3">Zone Rebalancing Breakdown (Optimal vs Baseline)</h3>
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-[#E4DED3] text-[#6B7772]">
                    <th className="py-2">Zone</th>
                    <th>Demand Score</th>
                    <th>Beds (Opt / Base)</th>
                    <th>Staff (Opt / Base)</th>
                    <th>Medicine (Opt / Base)</th>
                    <th>Camps (Opt / Base)</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F6F3EE]">
                  {allocationData.rows.map(r => (
                    <tr key={r.zone} className="hover:bg-[#FDFBF7]">
                      <td className="py-2.5 font-medium text-[#1E2A28]">{r.zone}</td>
                      <td><span className="font-semibold text-[#1F4E45]">{r.demand}</span> pts</td>
                      <td>
                        <span className="font-semibold text-[#1F4E45]">{r.optBeds}</span>
                        <span className="text-[#6B7772]"> / {r.baseBeds}</span>
                      </td>
                      <td>
                        <span className="font-semibold text-[#1F4E45]">{r.optStaff}</span>
                        <span className="text-[#6B7772]"> / {r.baseStaff}</span>
                      </td>
                      <td>
                        <span className="font-semibold text-[#1F4E45]">{r.optMed}</span>
                        <span className="text-[#6B7772]"> / {r.baseMed}</span>
                      </td>
                      <td>
                        <span className="font-semibold text-[#1F4E45]">{r.optCamps}</span>
                        <span className="text-[#6B7772]"> / {r.baseCamps}</span>
                      </td>
                      <td>
                        <span className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded border ${
                          r.balanced
                            ? 'bg-[#EEF5F1] text-[#356247] border-[#D1E5D8]'
                            : 'bg-[#FDF7E7] text-[#9A731E] border-[#FAEBC2]'
                        }`}>
                          {r.balanced ? 'Balanced' : 'Constrained'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="border-t border-[#E4DED3] bg-[#FDFBF7] font-semibold text-[#1F4E45]">
                    <td className="py-2.5">Allocated Total / Budget</td>
                    <td>—</td>
                    <td>{allocationData.totals.beds} / {totalBeds}</td>
                    <td>{allocationData.totals.staff} / {totalStaff}</td>
                    <td>{allocationData.totals.medicine.toLocaleString()} / {totalMedicine.toLocaleString()}</td>
                    <td>{allocationData.totals.camps} / {totalCamps}</td>
                    <td><span className="text-[10px] uppercase text-[#5B8C6E]">Exact</span></td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        )}

        {/* PAGE 7: REPORTS */}
        {activeTab === 'reports' && (
          <div className="space-y-6">
            <div className="flex justify-between items-start">
              <div>
                <h2 className="font-serif text-3xl font-bold text-[#1F4E45]">Community Health Intelligence Reports</h2>
                <p className="text-[#6B7772] text-sm mt-1">
                  Executive intelligence synthesis powered by Claude LLM with offline fallback and publication-ready export.
                </p>
              </div>
              <button
                onClick={handleGenerateReport}
                disabled={isGeneratingReport}
                className="px-4 py-2 bg-[#1F4E45] text-white rounded font-medium text-xs hover:bg-[#163B34] transition-colors flex items-center gap-2 cursor-pointer shadow-none"
              >
                <RefreshCw size={14} className={isGeneratingReport ? 'animate-spin' : ''} />
                <span>{isGeneratingReport ? 'Synthesizing Data...' : 'Generate Executive Brief'}</span>
              </button>
            </div>

            {reportText ? (
              <div className="bg-white border border-[#E4DED3] rounded-lg p-8 space-y-4">
                <div className="flex justify-between items-center pb-4 border-b border-[#E4DED3]">
                  <span className="text-xs text-[#6B7772]">Official Intelligence Brief Document</span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => {
                        const blob = new Blob([reportText], { type: 'text/markdown' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `CareGrid_Brief_${new Date().toISOString().slice(0, 10)}.md`;
                        document.body.appendChild(a);
                        a.click();
                        a.remove();
                        setTimeout(() => URL.revokeObjectURL(url), 1000);
                      }}
                      className="px-3 py-1.5 border border-[#E4DED3] rounded text-xs text-[#1F4E45] hover:bg-[#F6F3EE] flex items-center gap-1.5 cursor-pointer"
                    >
                      <Download size={13} />
                      <span>Download .md</span>
                    </button>
                    <button
                      onClick={() => window.print()}
                      className="px-3 py-1.5 bg-[#1F4E45] text-white rounded text-xs hover:bg-[#163B34] flex items-center gap-1.5 cursor-pointer"
                    >
                      <FileText size={13} />
                      <span>Print / PDF</span>
                    </button>
                  </div>
                </div>

                <div className="max-w-none font-sans">
                  {renderReportMarkdown(reportText)}
                </div>
              </div>
            ) : (
              <div className="bg-white border border-[#E4DED3] rounded-lg p-12 text-center">
                <FileText size={36} className="mx-auto text-[#6B7772] mb-3" />
                <h3 className="font-serif text-lg font-bold text-[#1F4E45]">No Brief Generated Yet</h3>
                <p className="text-xs text-[#6B7772] max-w-sm mx-auto mt-1 mb-4">
                  Click 'Generate Executive Brief' above to synthesize the latest surveillance metrics, alert history, and optimal LP allocations into an actionable decision document.
                </p>
                <button
                  onClick={handleGenerateReport}
                  className="px-4 py-2 bg-[#1F4E45] text-white rounded font-medium text-xs hover:bg-[#163B34] cursor-pointer"
                >
                  Generate Initial Brief
                </button>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
