import React from 'react';

function CrossingAlerts({ crossings, regions, onSelect }) {
  const regionById = Object.fromEntries(regions.map(r => [r.id, r]));
  return (
    <div className="crossing-alerts">
      <h2>Boundary Crossings</h2>
      {crossings && crossings.length > 0 ? (
        <ul>
          {crossings.map(crossing => {
            const region = regionById[crossing.region_id] || {};
            const high = region.properties && region.properties.severity === 'HIGH' && crossing.crossing_type === 'ENTRY';
            return (
              <li
                key={crossing.id}
                className={`crossing-${crossing.crossing_type.toLowerCase()}${high ? ' crossing-high' : ''}`}
                onClick={() => onSelect && onSelect(crossing)}
              >
                {high && '🚨 '}
                <strong>{crossing.asset_id}</strong> {crossing.crossing_type === 'ENTRY' ? 'entered' : 'exited'} {region.name || `region ${crossing.region_id}`}
                <span className="crossing-meta">{new Date(crossing.crossing_time).toLocaleString()}</span>
              </li>
            );
          })}
        </ul>
      ) : (
        <p style={{ color: '#666', fontStyle: 'italic' }}>No boundary crossings detected yet.</p>
      )}
    </div>
  );
}

export default CrossingAlerts;
