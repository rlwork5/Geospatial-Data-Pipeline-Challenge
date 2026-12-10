import React, { useState, useEffect, useRef, useCallback } from 'react';
import MapView from './components/MapView';
import DataGrid from './components/DataGrid';
import FilterPanel from './components/FilterPanel';
import CrossingAlerts from './components/CrossingAlerts';
import './App.css';

const API_BASE = '/api';
const POLL_MS = 2000;
const ALL_TYPES = ['VESSEL', 'AIRCRAFT', 'VEHICLE'];

const fetchJson = async (url) => {
  try {
    const res = await fetch(url);
    return res.ok ? await res.json() : null;
  } catch (err) {
    return null;
  }
};

function App() {
  // windowMin: 0 = all data, otherwise "the last N minutes of data" (relative to the newest report)
  const [filters, setFilters] = useState({ assetTypes: ALL_TYPES, windowMin: 0, regionId: '' });
  const [positions, setPositions] = useState([]);
  const [latest, setLatest] = useState([]);
  const [tracks, setTracks] = useState([]);
  const [regions, setRegions] = useState([]);
  const [crossings, setCrossings] = useState([]);
  const [selectedPosition, setSelectedPosition] = useState(null);
  const [selectedAssetId, setSelectedAssetId] = useState(null);
  const [live, setLive] = useState(true);

  // The poll timer outlives renders, so it reads the current filters through a ref
  const filtersRef = useRef(filters);
  filtersRef.current = filters;

  useEffect(() => {
    fetchJson(`${API_BASE}/regions`).then(data => data && setRegions(data));
  }, []);

  const refresh = useCallback(async () => {
    const f = filtersRef.current;
    const latestData = await fetchJson(`${API_BASE}/assets/latest`);
    if (!latestData) return;
    setLatest(latestData.positions);

    const dataEnd = latestData.positions.reduce((max, p) => Math.max(max, new Date(p.timestamp).getTime()), 0);
    const startIso = f.windowMin && dataEnd ? new Date(dataEnd - f.windowMin * 60000).toISOString() : null;
    const timeParam = startIso ? `&start_time=${startIso}` : '';

    let positionsUrl = `${API_BASE}/positions?limit=500${timeParam}`;
    if (f.assetTypes.length === 1) positionsUrl += `&asset_type=${f.assetTypes[0]}`;
    if (f.regionId) positionsUrl += `&region_id=${f.regionId}`;

    const [trackData, crossingData, positionData] = await Promise.all([
      fetchJson(`${API_BASE}/tracks?max_points=300${timeParam}`),
      fetchJson(`${API_BASE}/crossings?limit=100`),
      fetchJson(positionsUrl)
    ]);
    if (trackData) setTracks(trackData);
    if (crossingData) setCrossings(crossingData);
    if (positionData) setPositions(positionData.positions.sort((a, b) => b.id - a.id));
  }, []);

  // Poll so assets move and alerts appear while a feed is running
  useEffect(() => {
    refresh();
    if (!live) return undefined;
    const timer = setInterval(refresh, POLL_MS);
    return () => clearInterval(timer);
  }, [live, refresh]);

  // Filters apply instantly: refetch as soon as one changes
  useEffect(() => {
    refresh();
  }, [filters, refresh]);

  const handlePositionSelect = (position) => {
    setSelectedPosition(position);
    setSelectedAssetId(position.asset_id);
  };

  const handleCrossingSelect = (crossing) => {
    const [longitude, latitude] = crossing.position.coordinates;
    setSelectedPosition({ latitude, longitude });
    setSelectedAssetId(crossing.asset_id);
  };

  // What the user sees = everything that passes the type, time window and region filters
  const dataEnd = latest.reduce((max, p) => Math.max(max, new Date(p.timestamp).getTime()), 0);
  const windowStart = filters.windowMin && dataEnd ? dataEnd - filters.windowMin * 60000 : null;
  const typeOk = (assetType) => filters.assetTypes.includes(assetType);
  const assetTypeById = Object.fromEntries(latest.map(p => [p.asset_id, p.asset_type]));

  const visibleLatest = latest.filter(p => typeOk(p.asset_type) && (!windowStart || new Date(p.timestamp).getTime() >= windowStart));
  const visibleTracks = tracks.filter(t => typeOk(t.asset_type));
  const visiblePositions = positions.filter(p => typeOk(p.asset_type)).slice(0, 100);
  const visibleCrossings = crossings.filter(c =>
    typeOk(assetTypeById[c.asset_id]) &&
    (!windowStart || new Date(c.crossing_time).getTime() >= windowStart) &&
    (!filters.regionId || c.region_id === Number(filters.regionId))
  );

  return (
    <div className="App">
      <header>
        <h1>Geospatial Pipeline</h1>
        <div className="header-status">
          <span>{visibleLatest.length} assets tracked · {visibleCrossings.length} crossings</span>
          <label className="live-toggle" title="When on, the page refreshes itself every 2 seconds. Turn off to freeze the screen while you explain something; the data feed keeps running.">
            <input type="checkbox" checked={live} onChange={e => setLive(e.target.checked)} />
            <span className={live ? 'live-dot on' : 'live-dot'} /> {live ? 'Auto-refresh on' : 'Paused'}
          </label>
        </div>
      </header>
      <div className="main-content">
        <aside className="sidebar">
          <FilterPanel
            filters={filters}
            setFilters={setFilters}
            regions={regions}
            latest={latest}
            dataEnd={dataEnd}
          />
          <CrossingAlerts crossings={visibleCrossings} regions={regions} onSelect={handleCrossingSelect} />
        </aside>
        <MapView
          latest={visibleLatest}
          tracks={visibleTracks}
          regions={regions}
          crossings={visibleCrossings}
          selectedAssetId={selectedAssetId}
          selectedPosition={selectedPosition}
          selectedRegionId={filters.regionId ? Number(filters.regionId) : null}
          onAssetClick={setSelectedAssetId}
        />
        <DataGrid positions={visiblePositions} onPositionSelect={handlePositionSelect} />
      </div>
    </div>
  );
}

export default App;
