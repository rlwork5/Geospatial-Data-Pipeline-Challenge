import React from 'react';

const TYPES = [
  { type: 'VESSEL', label: 'Vessels', emoji: '🚢' },
  { type: 'AIRCRAFT', label: 'Aircraft', emoji: '✈️' },
  { type: 'VEHICLE', label: 'Vehicles', emoji: '🚚' }
];

const WINDOWS = [
  { minutes: 0, label: 'All data' },
  { minutes: 15, label: 'Last 15 min' },
  { minutes: 30, label: 'Last 30 min' },
  { minutes: 60, label: 'Last hour' }
];

const clock = (ms) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

function FilterPanel({ filters, setFilters, regions, latest, dataEnd }) {
  const countByType = latest.reduce((acc, p) => ({ ...acc, [p.asset_type]: (acc[p.asset_type] || 0) + 1 }), {});

  const toggleType = (type) => {
    const assetTypes = filters.assetTypes.includes(type)
      ? filters.assetTypes.filter(t => t !== type)
      : [...filters.assetTypes, type];
    setFilters({ ...filters, assetTypes });
  };

  const reset = () => setFilters({ assetTypes: TYPES.map(t => t.type), windowMin: 0, regionId: '' });

  const selectedRegion = regions.find(r => String(r.id) === String(filters.regionId));
  const windowHint = !dataEnd
    ? 'No data yet - run ./demo.sh'
    : filters.windowMin
      ? `Showing ${clock(dataEnd - filters.windowMin * 60000)} – ${clock(dataEnd)} (your local time)`
      : 'Showing everything received';

  return (
    <div className="filter-panel">
      <h2>Filters <button className="reset-link" onClick={reset}>Reset</button></h2>

      <h3>Show</h3>
      <div className="type-chips">
        {TYPES.map(({ type, label, emoji }) => (
          <button
            key={type}
            className={`chip${filters.assetTypes.includes(type) ? ' on' : ''}`}
            onClick={() => toggleType(type)}
          >
            {emoji} {label} <span className="chip-count">{countByType[type] || 0}</span>
          </button>
        ))}
      </div>

      <h3>Time window</h3>
      <select value={filters.windowMin} onChange={e => setFilters({ ...filters, windowMin: Number(e.target.value) })}>
        {WINDOWS.map(w => <option key={w.minutes} value={w.minutes}>{w.label}</option>)}
      </select>
      <p className="filter-hint">{windowHint}</p>

      <h3>Region</h3>
      <select value={filters.regionId} onChange={e => setFilters({ ...filters, regionId: e.target.value })}>
        <option value="">All regions</option>
        {regions.map(region => <option key={region.id} value={region.id}>{region.name}</option>)}
      </select>
      <p className="filter-hint">
        {selectedRegion
          ? `Map zooms to ${selectedRegion.name}; alerts and the table show only that region.`
          : 'Pick a region to zoom in and see only its activity.'}
      </p>
    </div>
  );
}

export default FilterPanel;
