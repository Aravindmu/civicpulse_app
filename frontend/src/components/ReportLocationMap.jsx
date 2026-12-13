function isValidCoordinate(value, minimum, maximum) {
  if (value == null || value === "") return false;
  const coordinate = Number(value);
  return Number.isFinite(coordinate) && coordinate >= minimum && coordinate <= maximum;
}

export function ReportLocationMap({ latitude, longitude, label = "Reported location" }) {
  if (!isValidCoordinate(latitude, -90, 90) || !isValidCoordinate(longitude, -180, 180)) {
    return null;
  }

  const lat = Number(latitude);
  const lng = Number(longitude);
  const delta = 0.008;
  const bounds = `${lng - delta},${lat - delta},${lng + delta},${lat + delta}`;
  const mapUrl = `https://www.openstreetmap.org/export/embed.html?bbox=${encodeURIComponent(bounds)}&layer=mapnik&marker=${encodeURIComponent(`${lat},${lng}`)}`;
  const directionsUrl = `https://www.openstreetmap.org/?mlat=${encodeURIComponent(lat)}&mlon=${encodeURIComponent(lng)}#map=16/${encodeURIComponent(lat)}/${encodeURIComponent(lng)}`;

  return (
    <div className="overflow-hidden rounded-md border border-slate-200">
      <iframe
        title={`${label} map`}
        src={mapUrl}
        loading="lazy"
        className="h-48 w-full border-0"
      />
      <div className="flex items-center justify-between gap-2 bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600">
        <span>{lat.toFixed(6)}, {lng.toFixed(6)}</span>
        <a href={directionsUrl} target="_blank" rel="noreferrer" className="font-medium text-emerald-700 hover:underline">
          Open map
        </a>
      </div>
    </div>
  );
}
