import { useEffect, useState } from "react";

export function formatEventDate(dateString) {
  if (!dateString) return "Unknown date";
  const parts = dateString.split("-").map(Number);
  if (parts.length === 3 && parts.every((n) => !Number.isNaN(n))) {
    const [year, month, day] = parts;
    return new Date(year, month - 1, day).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }
  return dateString;
}

export const TYPE_CLASS = {
  LOST: "badge-lost",
  FOUND: "badge-found",
};

export const STATUS_CLASS = {
  OPEN: "badge-open",
  CLAIMED: "badge-claimed",
  RETURNED: "badge-returned",
};

export default function ItemCard({ item, onSelectItem }) {
  const [imageError, setImageError] = useState(false);
  const typeClass = TYPE_CLASS[item.item_type] || "badge-neutral";
  const statusClass = STATUS_CLASS[item.status] || "badge-neutral";

  useEffect(() => {
    setImageError(false);
  }, [item.image_url]);

  const showImage = Boolean(item.image_url) && !imageError;

  return (
    <article className="card item-card">
      {showImage ? (
        <div className="item-image-container">
          <img
            src={item.image_url}
            alt={`${item.title} (${(item.item_type || "item").toLowerCase()} item)`}
            className="item-image"
            loading="lazy"
            onError={() => setImageError(true)}
          />
        </div>
      ) : (
        <div className="item-image-placeholder" aria-label="Item image placeholder">
          <span>
            {item.image_key
              ? "Image preview unavailable"
              : "No image provided"}
          </span>
        </div>
      )}

      <div className="badges-row">
        <span className={`badge ${typeClass}`}>{item.item_type}</span>
        <span className={`badge ${statusClass}`}>{item.status}</span>
      </div>

      <h3 className="item-title">{item.title}</h3>
      <p className="item-description">{item.description}</p>

      <dl className="item-meta">
        <div>
          <dt>Location</dt>
          <dd>{item.location}</dd>
        </div>
        <div>
          <dt>Date</dt>
          <dd>{formatEventDate(item.event_date)}</dd>
        </div>
      </dl>

      {onSelectItem && (
        <div className="card-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onSelectItem(item.id)}
          >
            View Details
          </button>
        </div>
      )}
    </article>
  );
}
