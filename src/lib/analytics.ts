export interface AnalyticsCase {
  id: string;
  date: string;
  zone: string;
  condition: string;
  ageGroup: string;
  gender: string;
  severity: number;
  waitHours: number;
  outcome: string;
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
  rationale: string;
  pcaX: string;
  pcaY: string;
  clusterId: number;
}

export interface AllocationRow {
  zone: string;
  demand: number;
  optBeds: number;
  baseBeds: number;
  optStaff: number;
  baseStaff: number;
  optMed: number;
  baseMed: number;
  optCamps: number;
  baseCamps: number;
  balanced: boolean;
}

export interface AllocationSummary {
  rows: AllocationRow[];
  optScore: number;
  baseScore: number;
  improvementPct: number;
  totals: {
    beds: number;
    staff: number;
    medicine: number;
    camps: number;
  };
}

export interface DescriptiveStatRow {
  metric: string;
  severity: string;
  waitHours: string;
  latitude: string;
  longitude: string;
}

export interface QualityStats {
  count: number;
  descriptiveRows: DescriptiveStatRow[];
  correlationLabels: string[];
  correlationMatrix: number[][];
}

export const CASE_SCALE_FACTOR = 21;

const PRIORITY_WEIGHT: Record<AnalyticsCase['priority'], number> = {
  Critical: 4,
  High: 3,
  Medium: 2,
  Low: 1,
};

const BASE_ZONE_DEMAND_WEIGHTS: Record<string, number> = {
  Riverfront: 1.45,
  'Central Plains': 1.35,
  Southport: 1.25,
  Meadowlands: 1.1,
  'Harbor Heights': 0.95,
  'East Ridge': 0.9,
  'North Hill': 0.85,
  'West End': 0.75,
};

export function allocateByLargestRemainder(
  totalBudget: number,
  weights: number[],
  minFloor = 0
): number[] {
  const n = weights.length;
  if (n === 0) return [];
  const budget = Math.max(0, Math.round(totalBudget));
  const floor = budget >= n * minFloor ? Math.max(0, Math.floor(minFloor)) : 0;
  const remainingBudget = budget - floor * n;

  const weightSum = weights.reduce((acc, w) => acc + Math.max(0, w), 0);
  const normalized =
    weightSum > 0
      ? weights.map((w) => Math.max(0, w) / weightSum)
      : weights.map(() => 1 / n);

  const exact = normalized.map((p) => p * remainingBudget);
  const floored = exact.map((q) => Math.floor(q));
  const left = remainingBudget - floored.reduce((acc, v) => acc + v, 0);

  const order = exact
    .map((q, idx) => ({ idx, frac: q - floored[idx], w: normalized[idx] }))
    .sort((a, b) => b.frac - a.frac || b.w - a.w || a.idx - b.idx);

  const result = floored.map((v) => v + floor);
  for (let i = 0; i < left; i++) {
    result[order[i % n].idx] += 1;
  }
  return result;
}

export function computeKpis(
  cases: AnalyticsCase[],
  totalBeds: number
): {
  cases: number;
  avgWait: string;
  resolutionRate: string;
  capacityLoad: string;
  unmetDemand: string;
  unmetDemandValue: number;
} {
  const total = cases.length;
  if (total === 0) {
    return {
      cases: 0,
      avgWait: '0.0h',
      resolutionRate: '0.0%',
      capacityLoad: '0.0%',
      unmetDemand: '0.0%',
      unmetDemandValue: 0,
    };
  }

  const avgWaitNum = cases.reduce((acc, c) => acc + c.waitHours, 0) / total;
  const resolvedCount = cases.filter(
    (c) => c.outcome === 'Resolved' || c.outcome === 'Admitted'
  ).length;
  const resolutionNum = (resolvedCount / total) * 100;

  const highRiskCases = cases.filter(
    (c) => c.priority === 'Critical' || c.priority === 'High'
  );
  const unmetHighRisk = highRiskCases.filter((c) => c.waitHours > 5.0).length;
  const unmetNum =
    highRiskCases.length > 0 ? (unmetHighRisk / highRiskCases.length) * 100 : 0;

  const scaledCases = total * CASE_SCALE_FACTOR;
  const capacityDenominator = Math.max(1, totalBeds * 13.5);
  const loadNum = Math.min(100, (scaledCases / capacityDenominator) * 100);

  return {
    cases: scaledCases,
    avgWait: `${avgWaitNum.toFixed(1)}h`,
    resolutionRate: `${resolutionNum.toFixed(1)}%`,
    capacityLoad: `${loadNum.toFixed(1)}%`,
    unmetDemand: `${unmetNum.toFixed(1)}%`,
    unmetDemandValue: Number(unmetNum.toFixed(1)),
  };
}

export function computeAllocation(
  zones: string[],
  cases: AnalyticsCase[],
  totalBeds: number,
  totalStaff: number,
  totalMedicine: number,
  totalCamps: number
): AllocationSummary {
  const n = zones.length;
  if (n === 0) {
    return {
      rows: [],
      optScore: 0,
      baseScore: 0,
      improvementPct: 0,
      totals: { beds: 0, staff: 0, medicine: 0, camps: 0 },
    };
  }

  // Compute priority-weighted demand score per zone from filtered cases
  const rawScores = zones.map((zone) => {
    const zCases = cases.filter((c) => c.zone === zone);
    if (zCases.length === 0) {
      return BASE_ZONE_DEMAND_WEIGHTS[zone] ?? 1.0;
    }
    const weighted = zCases.reduce(
      (sum, c) => sum + PRIORITY_WEIGHT[c.priority] * (0.5 + c.severity / 10),
      0
    );
    return Math.max(0.5, weighted);
  });

  const avgRaw = rawScores.reduce((a, b) => a + b, 0) / n;
  const weights = rawScores.map((s) => s / Math.max(0.001, avgRaw));
  const totalWeight = weights.reduce((a, b) => a + b, 0);

  const optBedsArr = allocateByLargestRemainder(totalBeds, weights, 1);
  const optStaffArr = allocateByLargestRemainder(totalStaff, weights, 1);
  const optMedArr = allocateByLargestRemainder(totalMedicine, weights, 1);
  const optCampsArr = allocateByLargestRemainder(totalCamps, weights, 1);

  const equalWeights = zones.map(() => 1);
  const baseBedsArr = allocateByLargestRemainder(totalBeds, equalWeights, 0);
  const baseStaffArr = allocateByLargestRemainder(totalStaff, equalWeights, 0);
  const baseMedArr = allocateByLargestRemainder(totalMedicine, equalWeights, 0);
  const baseCampsArr = allocateByLargestRemainder(totalCamps, equalWeights, 0);

  // Target network demand slightly above default budget so coverage reflects scarcity realistically
  const networkDemandBeds = 480;
  const networkDemandStaff = 265;
  const networkDemandMed = 14000;
  const networkDemandCamps = 26;

  let optWeightedCov = 0;
  let baseWeightedCov = 0;

  const rows: AllocationRow[] = zones.map((zone, idx) => {
    const share = weights[idx] / totalWeight;
    const demBeds = Math.max(1, networkDemandBeds * share);
    const demStaff = Math.max(1, networkDemandStaff * share);
    const demMed = Math.max(1, networkDemandMed * share);
    const demCamps = Math.max(1, networkDemandCamps * share);

    const optCov =
      (Math.min(1, optBedsArr[idx] / demBeds) +
        Math.min(1, optStaffArr[idx] / demStaff) +
        Math.min(1, optMedArr[idx] / demMed) +
        Math.min(1, optCampsArr[idx] / demCamps)) /
      4;

    const baseCov =
      (Math.min(1, baseBedsArr[idx] / demBeds) +
        Math.min(1, baseStaffArr[idx] / demStaff) +
        Math.min(1, baseMedArr[idx] / demMed) +
        Math.min(1, baseCampsArr[idx] / demCamps)) /
      4;

    optWeightedCov += share * optCov;
    baseWeightedCov += share * baseCov;

    return {
      zone,
      demand: Math.round(weights[idx] * 110),
      optBeds: optBedsArr[idx],
      baseBeds: baseBedsArr[idx],
      optStaff: optStaffArr[idx],
      baseStaff: baseStaffArr[idx],
      optMed: optMedArr[idx],
      baseMed: baseMedArr[idx],
      optCamps: optCampsArr[idx],
      baseCamps: baseCampsArr[idx],
      balanced: optCov >= 0.8,
    };
  });

  const optScore = Number((optWeightedCov * 100).toFixed(1));
  const baseScore = Number((baseWeightedCov * 100).toFixed(1));
  const improvementPct = Number((optScore - baseScore).toFixed(1));

  return {
    rows,
    optScore,
    baseScore,
    improvementPct,
    totals: {
      beds: optBedsArr.reduce((a, b) => a + b, 0),
      staff: optStaffArr.reduce((a, b) => a + b, 0),
      medicine: optMedArr.reduce((a, b) => a + b, 0),
      camps: optCampsArr.reduce((a, b) => a + b, 0),
    },
  };
}

function mean(values: number[]): number {
  if (values.length === 0) return 0;
  return values.reduce((a, b) => a + b, 0) / values.length;
}

function stdDev(values: number[]): number {
  if (values.length < 2) return 0;
  const m = mean(values);
  const variance = values.reduce((acc, v) => acc + (v - m) ** 2, 0) / (values.length - 1);
  return Math.sqrt(variance);
}

function quantile(sorted: number[], q: number): number {
  if (sorted.length === 0) return 0;
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  if (sorted[base + 1] !== undefined) {
    return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
  }
  return sorted[base];
}

function pearson(xs: number[], ys: number[]): number {
  const n = Math.min(xs.length, ys.length);
  if (n < 2) return 0;
  const mx = mean(xs);
  const my = mean(ys);
  let num = 0;
  let dx = 0;
  let dy = 0;
  for (let i = 0; i < n; i++) {
    const vx = xs[i] - mx;
    const vy = ys[i] - my;
    num += vx * vy;
    dx += vx * vx;
    dy += vy * vy;
  }
  const denom = Math.sqrt(dx * dy);
  return denom === 0 ? 0 : Number((num / denom).toFixed(2));
}

export function computeQualityStats(
  cases: AnalyticsCase[],
  zoneMeta: Record<string, { lat: number; lng: number }>
): QualityStats {
  const sev = cases.map((c) => c.severity);
  const wait = cases.map((c) => c.waitHours);
  const prio = cases.map((c) => PRIORITY_WEIGHT[c.priority]);
  const lat = cases.map((c) => zoneMeta[c.zone]?.lat ?? 37.77);
  const lng = cases.map((c) => zoneMeta[c.zone]?.lng ?? -122.42);

  const sSev = [...sev].sort((a, b) => a - b);
  const sWait = [...wait].sort((a, b) => a - b);
  const sLat = [...lat].sort((a, b) => a - b);
  const sLng = [...lng].sort((a, b) => a - b);

  const scaledCount = cases.length * CASE_SCALE_FACTOR;

  const descriptiveRows: DescriptiveStatRow[] = [
    {
      metric: 'Count (Scaled)',
      severity: scaledCount.toLocaleString(),
      waitHours: scaledCount.toLocaleString(),
      latitude: scaledCount.toLocaleString(),
      longitude: scaledCount.toLocaleString(),
    },
    {
      metric: 'Mean',
      severity: mean(sev).toFixed(2),
      waitHours: mean(wait).toFixed(2),
      latitude: mean(lat).toFixed(3),
      longitude: mean(lng).toFixed(3),
    },
    {
      metric: 'Std Dev',
      severity: stdDev(sev).toFixed(2),
      waitHours: stdDev(wait).toFixed(2),
      latitude: stdDev(lat).toFixed(3),
      longitude: stdDev(lng).toFixed(3),
    },
    {
      metric: '25% (Q1)',
      severity: quantile(sSev, 0.25).toFixed(2),
      waitHours: quantile(sWait, 0.25).toFixed(2),
      latitude: quantile(sLat, 0.25).toFixed(3),
      longitude: quantile(sLng, 0.25).toFixed(3),
    },
    {
      metric: 'Median',
      severity: quantile(sSev, 0.5).toFixed(2),
      waitHours: quantile(sWait, 0.5).toFixed(2),
      latitude: quantile(sLat, 0.5).toFixed(3),
      longitude: quantile(sLng, 0.5).toFixed(3),
    },
    {
      metric: '75% (Q3)',
      severity: quantile(sSev, 0.75).toFixed(2),
      waitHours: quantile(sWait, 0.75).toFixed(2),
      latitude: quantile(sLat, 0.75).toFixed(3),
      longitude: quantile(sLng, 0.75).toFixed(3),
    },
    {
      metric: 'Max',
      severity: (sSev[sSev.length - 1] ?? 0).toFixed(2),
      waitHours: (sWait[sWait.length - 1] ?? 0).toFixed(2),
      latitude: (sLat[sLat.length - 1] ?? 0).toFixed(3),
      longitude: (sLng[sLng.length - 1] ?? 0).toFixed(3),
    },
  ];

  const vectors = [sev, wait, prio, lat];
  const correlationLabels = ['Severity', 'Wait Hrs', 'Priority', 'Latitude'];
  const correlationMatrix = vectors.map((row) =>
    vectors.map((col, idx) => (row === col ? 1 : pearson(row, vectors[idx])))
  );

  return {
    count: scaledCount,
    descriptiveRows,
    correlationLabels,
    correlationMatrix,
  };
}
