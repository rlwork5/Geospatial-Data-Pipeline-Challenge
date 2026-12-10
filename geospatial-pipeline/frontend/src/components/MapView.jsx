import React, { useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polygon, Polyline, CircleMarker, Tooltip, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const ASSET_STYLE = {
  VESSEL: { color: '#0077b6', emoji: '🚢' },
  AIRCRAFT: { color: '#d62828', emoji: '✈️' },
  VEHICLE: { color: '#2a9d3f', emoji: '🚚' }
};

const REGION_COLORS = {
  BAY: '#3a86ff',
  CHOKEPOINT: '#00a6a6',
  RESTRICTED: '#e63946',
  PORT: '#f77f00',
  AIRSPACE: '#8338ec'
};

const assetIcon = (assetType, selected) => {
  const style = ASSET_STYLE[assetType] || { color: '#555', emoji: '📍' };
  return L.divIcon({
    className: '',
    html: `<div class="asset-marker${selected ? ' selected' : ''}" style="border-color:${style.color}">${style.emoji}</div>`,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
    popupAnchor: [0, -15]
  });
};

const DEFAULT_CENTER = [37.78, -122.38];
const DEFAULT_ZOOM = 10;

// Moves the map: to a clicked crossing/position, or to fit the selected region
function MapController({ selectedPosition, regions, selectedRegionId }) {
  const map = useMap();
  useEffect(() => {
    if (selectedPosition) {
      map.setView([selectedPosition.latitude, selectedPosition.longitude], 13);
    }
  }, [selectedPosition, map]);
  useEffect(() => {
    const region = regions.find(r => r.id === selectedRegionId);
    if (region) {
      const bounds = L.latLngBounds(region.boundary.coordinates[0].map(coord => [coord[1], coord[0]]));
      map.fitBounds(bounds, { padding: [40, 40] });
    } else {
      map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
    }
  }, [selectedRegionId, regions, map]);
  return null;
}

function MapView({ latest, tracks, regions, crossings, selectedAssetId, selectedPosition, selectedRegionId, onAssetClick }) {
  const regionName = (id) => (regions.find(r => r.id === id) || {}).name || `Region ${id}`;
  return (
    <div className="map-view">
      <MapContainer center={DEFAULT_CENTER} zoom={DEFAULT_ZOOM} style={{ height: '560px', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          referrerPolicy="strict-origin-when-cross-origin"
        />
        <MapController selectedPosition={selectedPosition} regions={regions} selectedRegionId={selectedRegionId} />
        {regions.map(region => {
          const color = REGION_COLORS[region.region_type] || '#3a86ff';
          const dimmed = selectedRegionId && region.id !== selectedRegionId;
          const chosen = region.id === selectedRegionId;
          return (
            <Polygon
              key={region.id}
              positions={region.boundary.coordinates[0].map(coord => [coord[1], coord[0]])}
              pathOptions={{
                color,
                weight: chosen ? 4 : 2,
                opacity: dimmed ? 0.25 : 1,
                fillOpacity: dimmed ? 0.02 : chosen ? 0.3 : region.region_type === 'RESTRICTED' ? 0.25 : 0.08
              }}
            >
              <Tooltip sticky>{region.name} ({region.region_type})</Tooltip>
            </Polygon>
          );
        })}
        {tracks.map(track => (
          <Polyline
            key={track.asset_id}
            positions={track.track.coordinates.map(coord => [coord[1], coord[0]])}
            pathOptions={{
              color: (ASSET_STYLE[track.asset_type] || {}).color || '#555',
              weight: track.asset_id === selectedAssetId ? 4 : 2,
              opacity: track.asset_id === selectedAssetId ? 1 : 0.5
            }}
          />
        ))}
        {crossings.map(c => (
          <CircleMarker
            key={c.id}
            center={[c.position.coordinates[1], c.position.coordinates[0]]}
            radius={6}
            pathOptions={{
              color: '#fff',
              weight: 2,
              fillColor: c.crossing_type === 'ENTRY' ? '#2a9d3f' : '#f77f00',
              fillOpacity: 1
            }}
          >
            <Popup>
              <strong>{c.asset_id}</strong> {c.crossing_type} {regionName(c.region_id)}
              <br />{new Date(c.crossing_time).toLocaleString()}
            </Popup>
          </CircleMarker>
        ))}
        {latest.map(pos => (
          <Marker
            key={pos.asset_id}
            position={[pos.latitude, pos.longitude]}
            icon={assetIcon(pos.asset_type, pos.asset_id === selectedAssetId)}
            eventHandlers={{ click: () => onAssetClick(pos.asset_id) }}
          >
            <Popup>
              <strong>{pos.asset_id}</strong> ({pos.asset_type})
              <br />{pos.speed_knots} kn · heading {pos.heading}°
              {pos.metadata && Object.entries(pos.metadata).map(([key, value]) => (
                <div key={key}>{key}: {String(value)}</div>
              ))}
              <div>{new Date(pos.timestamp).toLocaleString()}</div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
      <div className="map-legend">
        <span><i style={{ background: '#2a9d3f' }} /> ENTRY</span>
        <span><i style={{ background: '#f77f00' }} /> EXIT</span>
        {Object.entries(REGION_COLORS).map(([type, color]) => (
          <span key={type}><i style={{ background: color, opacity: 0.6 }} /> {type}</span>
        ))}
      </div>
    </div>
  );
}

export default MapView;
