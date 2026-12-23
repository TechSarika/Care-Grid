import React, { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import { LocateFixed, Layers } from 'lucide-react';

export interface ZoneCaseInput {
  id: string;
  zone: string;
  condition: string;
  severity: number;
  waitHours: number;
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
}

interface ZoneMeta {
  lat: number;
  lng: number;
  centerName: string;
  beds: number;
  staff: number;
}

export const ZONE_METADATA: Record<string, ZoneMeta> = {
  'Central Plains': {
    lat: 37.7749,
    lng: -122.4194,
    centerName: 'Central General Health Clinic',
    beds: 85,
    staff: 48,
  },
  'North Hill': {
    lat: 37.798,
    lng: -122.415,
    centerName: 'North Hill Community Dispensary',
    beds: 45,
    staff: 25,
  },
  Riverfront: {
    lat: 37.785,
    lng: -122.39,
    centerName: 'Riverfront Urgent Response Center',
    beds: 60,
    staff: 35,
  },
  'East Ridge': {
    lat: 37.76,
    lng: -122.385,
    centerName: 'East Ridge Family Care Post',
    beds: 40,
    staff: 22,
  },
  Meadowlands: {
    lat: 37.74,
    lng: -122.41,
    centerName: 'Meadowlands Maternal & Child Center',
    beds: 55,
    staff: 30,
  },
  Southport: {
    lat: 37.725,
    lng: -122.435,
    centerName: 'Southport Civic Health Hub',
    beds: 70,
    staff: 40,
  },
  'West End': {
    lat: 37.76,
    lng: -122.46,
    centerName: 'West End Ambulatory Station',
    beds: 35,
    staff: 20,
  },
  'Harbor Heights': {
    lat: 37.8,
    lng: -122.44,
    centerName: 'Harbor Heights Primary Outreach',
    beds: 50,
    staff: 28,
  },
};

function getSeverityColor(avgSeverity: number): string {
  if (avgSeverity >= 7.0) return '#B3392B'; // Critical
  if (avgSeverity >= 6.3) return '#C8553D'; // Terracotta
  if (avgSeverity >= 5.7) return '#D9A441'; // Ochre
  return '#5B8C6E'; // Sage / Low
}

// Deterministic pseudo-random offset from case id so dots stay stable across renders
function hashOffset(id: string, salt: number): number {
  let hash = salt;
  for (let i = 0; i < id.length; i++) {
    hash = (hash * 31 + id.charCodeAt(i)) | 0;
  }
  const normalized = ((hash & 0xffff) / 0xffff) * 2 - 1;
  return normalized * 0.0085;
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

interface ZoneDensityMapProps {
  cases: ZoneCaseInput[];
  selectedZones: string[];
  scaleFactor?: number;
}

type BasemapStyle = 'light' | 'street';

export function ZoneDensityMap({
  cases,
  selectedZones,
  scaleFactor = 21,
}: ZoneDensityMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);

  const [basemap, setBasemap] = useState<BasemapStyle>('light');
  const [viewMode, setViewMode] = useState<'zones' | 'cases'>('zones');
  const [tileError, setTileError] = useState(false);

  const zoneStats = useMemo(() => {
    const grouped: Record<
      string,
      {
        count: number;
        severitySum: number;
        waitSum: number;
        criticalCount: number;
      }
    > = {};

    for (const c of cases) {
      if (!grouped[c.zone]) {
        grouped[c.zone] = { count: 0, severitySum: 0, waitSum: 0, criticalCount: 0 };
      }
      grouped[c.zone].count += 1;
      grouped[c.zone].severitySum += c.severity;
      grouped[c.zone].waitSum += c.waitHours;
      if (c.priority === 'Critical') grouped[c.zone].criticalCount += 1;
    }

    return selectedZones
      .filter((zone) => ZONE_METADATA[zone])
      .map((zone) => {
        const meta = ZONE_METADATA[zone];
        const g = grouped[zone];
        const sampleCount = g ? g.count : 0;
        const avgSeverity = sampleCount > 0 ? g.severitySum / sampleCount : 0;
        const avgWait = sampleCount > 0 ? g.waitSum / sampleCount : 0;
        const scaledCases = sampleCount * scaleFactor;
        const scaledCritical = g ? g.criticalCount * scaleFactor : 0;

        return {
          zone,
          lat: meta.lat,
          lng: meta.lng,
          centerName: meta.centerName,
          beds: meta.beds,
          staff: meta.staff,
          sampleCount,
          scaledCases,
          scaledCritical,
          avgSeverity,
          avgWait,
        };
      })
      .filter((z) => z.sampleCount > 0);
  }, [cases, selectedZones, scaleFactor]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [37.764, -122.42],
      zoom: 12,
      minZoom: 10,
      maxZoom: 16,
      scrollWheelZoom: false,
      zoomControl: true,
      attributionControl: true,
    });

    const markersLayer = L.layerGroup().addTo(map);
    mapRef.current = map;
    markersLayerRef.current = markersLayer;

    // Ensure Leaflet measures the real flex/grid dimensions after mount
    const resizeObserver = new ResizeObserver(() => {
      map.invalidateSize({ animate: false });
    });
    resizeObserver.observe(containerRef.current);

    const frame = requestAnimationFrame(() => {
      map.invalidateSize({ animate: false });
    });

    return () => {
      cancelAnimationFrame(frame);
      resizeObserver.disconnect();
      map.remove();
      mapRef.current = null;
      tileLayerRef.current = null;
      markersLayerRef.current = null;
    };
  }, []);

  // Swap basemap tiles cleanly
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
      tileLayerRef.current = null;
    }

    setTileError(false);
    let failedCount = 0;

    const url =
      basemap === 'light'
        ? 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png'
        : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

    const attribution =
      basemap === 'light'
        ? '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions" target="_blank" rel="noreferrer">CARTO</a>'
        : '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

    const layer = L.tileLayer(url, {
      attribution,
      subdomains: basemap === 'light' ? 'abcd' : 'abc',
      maxZoom: 19,
    });

    layer.on('tileerror', () => {
      failedCount += 1;
      if (failedCount >= 4) {
        setTileError(true);
      }
    });

    layer.on('tileload', () => {
      setTileError(false);
    });

    layer.addTo(map);
    layer.bringToBack();
    tileLayerRef.current = layer;
  }, [basemap]);

  // Render markers and fit bounds when filters or mode change
  useEffect(() => {
    const map = mapRef.current;
    const layer = markersLayerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();

    if (zoneStats.length === 0) return;

    const maxCases = Math.max(...zoneStats.map((z) => z.scaledCases), 1);

    if (viewMode === 'cases') {
      // Individual jittered case points around their zone coordinates
      for (const c of cases) {
        const meta = ZONE_METADATA[c.zone];
        if (!meta || !selectedZones.includes(c.zone)) continue;
        const lat = meta.lat + hashOffset(c.id, 17);
        const lng = meta.lng + hashOffset(c.id, 53);
        const color =
          c.priority === 'Critical'
            ? '#B3392B'
            : c.priority === 'High'
              ? '#D9822B'
              : c.priority === 'Medium'
                ? '#D9A441'
                : '#5B8C6E';

        const dot = L.circleMarker([lat, lng], {
          radius: c.priority === 'Critical' ? 5 : 3.5,
          color: '#FFFFFF',
          weight: 1,
          fillColor: color,
          fillOpacity: 0.78,
        });

        dot.bindTooltip(
          `<div style="font-family: Inter, sans-serif; font-size: 11px; color: #1E2A28;">
            <strong style="color: #1F4E45;">${escapeHtml(c.id)}</strong> · ${escapeHtml(c.zone)}<br/>
            ${escapeHtml(c.condition)} · ${escapeHtml(c.priority)}<br/>
            Severity ${c.severity.toFixed(1)}/10 · Wait ${c.waitHours.toFixed(1)}h
          </div>`,
          { direction: 'top', offset: [0, -4] }
        );

        dot.addTo(layer);
      }
    }

    // Always render zone clinic centroid markers (scaled bubbles in 'zones' mode, subtle pins in 'cases' mode)
    for (const z of zoneStats) {
      const color = getSeverityColor(z.avgSeverity);
      const radius =
        viewMode === 'zones'
          ? 12 + Math.sqrt(z.scaledCases / maxCases) * 18
          : 7;

      const marker = L.circleMarker([z.lat, z.lng], {
        radius,
        color: '#FFFFFF',
        weight: 2,
        fillColor: viewMode === 'zones' ? color : '#1F4E45',
        fillOpacity: viewMode === 'zones' ? 0.88 : 0.95,
      });

      // Clean inline label centered inside zone bubble when in 'zones' mode
      if (viewMode === 'zones') {
        const labelIcon = L.divIcon({
          className: 'caregrid-zone-label',
          html: `<div style="
            font-family: Inter, sans-serif;
            font-size: 10px;
            font-weight: 700;
            color: #FFFFFF;
            text-align: center;
            line-height: 1;
            pointer-events: none;
            text-shadow: 0 1px 2px rgba(0,0,0,0.28);
          ">${z.avgSeverity.toFixed(1)}</div>`,
          iconSize: [32, 12],
          iconAnchor: [16, 6],
        });
        L.marker([z.lat, z.lng], { icon: labelIcon, interactive: false }).addTo(layer);

        // Subtle zone caption just beneath the bubble
        const nameIcon = L.divIcon({
          className: 'caregrid-zone-caption',
          html: `<div style="
            display: inline-block;
            transform: translateX(-50%);
            font-family: Inter, sans-serif;
            font-size: 10px;
            font-weight: 600;
            color: #1E2A28;
            background: rgba(255,255,255,0.92);
            border: 1px solid #E4DED3;
            border-radius: 3px;
            padding: 1px 5px;
            white-space: nowrap;
            pointer-events: none;
          ">${escapeHtml(z.zone)}</div>`,
          iconSize: [0, 0],
          iconAnchor: [0, -radius - 4],
        });
        L.marker([z.lat, z.lng], { icon: nameIcon, interactive: false }).addTo(layer);
      }

      const popupHtml = `
        <div style="font-family: Inter, sans-serif; min-width: 210px; color: #1E2A28; line-height: 1.45;">
          <div style="font-family: Fraunces, Georgia, serif; font-size: 14px; font-weight: 600; color: #1F4E45; margin-bottom: 2px;">
            ${escapeHtml(z.zone)}
          </div>
          <div style="font-size: 11px; color: #6B7772; margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid #E4DED3;">
            ${escapeHtml(z.centerName)}
          </div>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 6px; font-size: 11px;">
            <div>
              <span style="color: #6B7772; display: block; font-size: 10px; text-transform: uppercase;">Total Cases</span>
              <strong>${z.scaledCases.toLocaleString()}</strong>
            </div>
            <div>
              <span style="color: #6B7772; display: block; font-size: 10px; text-transform: uppercase;">Critical</span>
              <strong style="color: #B3392B;">${z.scaledCritical.toLocaleString()}</strong>
            </div>
            <div>
              <span style="color: #6B7772; display: block; font-size: 10px; text-transform: uppercase;">Avg Severity</span>
              <strong style="color: ${color};">${z.avgSeverity.toFixed(1)} / 10</strong>
            </div>
            <div>
              <span style="color: #6B7772; display: block; font-size: 10px; text-transform: uppercase;">Avg Wait</span>
              <strong>${z.avgWait.toFixed(1)} hrs</strong>
            </div>
          </div>
          <div style="margin-top: 8px; padding-top: 6px; border-top: 1px solid #F6F3EE; font-size: 11px; color: #6B7772;">
            Capacity: ${z.beds} beds · ${z.staff} clinical staff
          </div>
        </div>
      `;

      marker.bindPopup(popupHtml, { maxWidth: 260, closeButton: true });
      marker.bindTooltip(
        `<div style="font-family: Inter, sans-serif; font-size: 11px; color: #1E2A28;">
          <strong style="color: #1F4E45;">${escapeHtml(z.zone)}</strong> · ${z.scaledCases.toLocaleString()} cases (Avg Sev ${z.avgSeverity.toFixed(1)})
        </div>`,
        { direction: 'top', offset: [0, -radius] }
      );

      marker.addTo(layer);
    }

    const bounds = L.latLngBounds(zoneStats.map((z) => [z.lat, z.lng] as [number, number]));
    map.fitBounds(bounds, { padding: [44, 44], maxZoom: 13 });
  }, [zoneStats, cases, selectedZones, viewMode]);

  const handleResetView = () => {
    const map = mapRef.current;
    if (!map || zoneStats.length === 0) return;
    const bounds = L.latLngBounds(zoneStats.map((z) => [z.lat, z.lng] as [number, number]));
    map.fitBounds(bounds, { padding: [44, 44], maxZoom: 13 });
  };

  return (
    <div className="bg-white border border-[#E4DED3] rounded-lg p-5 flex flex-col h-full">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
        <div>
          <h3 className="font-serif text-base font-semibold text-[#1F4E45]">
            Geographic Triage Density Map
          </h3>
          <p className="text-xs text-[#6B7772] mt-0.5">
            {zoneStats.length} active zone{zoneStats.length === 1 ? '' : 's'} · click any marker for clinic capacity &amp; acuity details
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center bg-[#F6F3EE] p-0.5 rounded border border-[#E4DED3] text-[11px]">
            <button
              type="button"
              onClick={() => setViewMode('zones')}
              className={`px-2.5 py-1 rounded transition-colors cursor-pointer ${
                viewMode === 'zones'
                  ? 'bg-white text-[#1F4E45] font-semibold border border-[#E4DED3]'
                  : 'text-[#6B7772] hover:text-[#1E2A28]'
              }`}
            >
              Zones
            </button>
            <button
              type="button"
              onClick={() => setViewMode('cases')}
              className={`px-2.5 py-1 rounded transition-colors cursor-pointer ${
                viewMode === 'cases'
                  ? 'bg-white text-[#1F4E45] font-semibold border border-[#E4DED3]'
                  : 'text-[#6B7772] hover:text-[#1E2A28]'
              }`}
            >
              Case Points
            </button>
          </div>

          <button
            type="button"
            onClick={() => setBasemap((prev) => (prev === 'light' ? 'street' : 'light'))}
            className="flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium text-[#1F4E45] bg-[#F6F3EE] border border-[#E4DED3] rounded hover:bg-[#ECE7DE] transition-colors cursor-pointer"
            title="Switch basemap style"
          >
            <Layers size={12} />
            <span>{basemap === 'light' ? 'Editorial' : 'OSM Street'}</span>
          </button>

          <button
            type="button"
            onClick={handleResetView}
            className="p-1.5 text-[#1F4E45] bg-[#F6F3EE] border border-[#E4DED3] rounded hover:bg-[#ECE7DE] transition-colors cursor-pointer"
            title="Reset map bounds"
            aria-label="Reset map view"
          >
            <LocateFixed size={13} />
          </button>
        </div>
      </div>

      <div className="relative w-full h-[340px] rounded border border-[#E4DED3] overflow-hidden bg-[#F6F3EE]">
        <div ref={containerRef} className="w-full h-full z-0" />

        {zoneStats.length === 0 && (
          <div className="absolute inset-0 z-[500] flex items-center justify-center bg-[#F6F3EE]/90 text-xs text-[#6B7772]">
            Select at least one operational zone and condition in the sidebar to display map markers.
          </div>
        )}

        {tileError && (
          <div className="absolute top-2 right-2 z-[500] bg-white/95 border border-[#E4DED3] rounded px-2.5 py-1 text-[10px] text-[#C8553D]">
            Basemap tiles unavailable — showing coordinate layer.
          </div>
        )}

        <div className="absolute bottom-2 left-2 z-[450] bg-white/95 border border-[#E4DED3] rounded px-2.5 py-1.5 flex items-center gap-3 text-[10px] text-[#1E2A28]">
          <span className="font-semibold uppercase tracking-wide text-[#6B7772]">
            {viewMode === 'zones' ? 'Avg Severity' : 'Priority'}
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-[#5B8C6E]" />
            Low
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-[#D9A441]" />
            Moderate
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-[#C8553D]" />
            Elevated
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-[#B3392B]" />
            Critical
          </span>
        </div>
      </div>
    </div>
  );
}
