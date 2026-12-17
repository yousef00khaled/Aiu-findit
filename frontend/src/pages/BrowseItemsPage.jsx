import { useEffect, useState } from "react";
import ItemCard from "../components/ItemCard.jsx";
import { fetchItems } from "../services/itemsService.js";

export default function BrowseItemsPage({ onSelectItem }) {
  const [items, setItems] = useState([]);
  const [itemType, setItemType] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function loadItems() {
      setLoading(true);
      setError(null);

      try {
        const data = await fetchItems({
          itemType,
          status,
          signal: controller.signal,
        });
        setItems(Array.isArray(data) ? data : []);
      } catch (err) {
        if (err.name === "AbortError") {
          return;
        }
        setError(err.message || "Unable to load items.");
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadItems();

    return () => {
      controller.abort();
    };
  }, [itemType, status, reloadCount]);

  const hasActiveFilters = Boolean(itemType || status);

  function handleClearFilters() {
    setItemType("");
    setStatus("");
  }

  function handleRetry() {
    setReloadCount((count) => count + 1);
  }

  return (
    <main className="section browse-page">
      <div className="container">
        <div className="browse-header">
          <div>
            <h1>Browse Lost &amp; Found Items</h1>
            <p>Search recent campus reports and filter by type or status.</p>
          </div>
        </div>

        <section className="filters-bar" aria-label="Item filters">
          <div className="filter-group">
            <label htmlFor="filter-item-type">Item Type</label>
            <select
              id="filter-item-type"
              value={itemType}
              onChange={(e) => setItemType(e.target.value)}
            >
              <option value="">All Types</option>
              <option value="LOST">Lost</option>
              <option value="FOUND">Found</option>
            </select>
          </div>

          <div className="filter-group">
            <label htmlFor="filter-status">Status</label>
            <select
              id="filter-status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="OPEN">Open</option>
              <option value="CLAIMED">Claimed</option>
              <option value="RETURNED">Returned</option>
            </select>
          </div>

          <div className="filter-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClearFilters}
              disabled={!hasActiveFilters}
            >
              Clear Filters
            </button>
          </div>
        </section>

        {loading && (
          <div className="state-box" role="status" aria-live="polite">
            <p>Loading items...</p>
          </div>
        )}

        {!loading && error && (
          <div className="state-box state-error" role="alert">
            <p>Could not load items: {error}</p>
            <button type="button" className="btn btn-primary" onClick={handleRetry}>
              Retry
            </button>
          </div>
        )}

        {!loading && !error && items.length === 0 && (
          <div className="state-box">
            <p>
              {hasActiveFilters
                ? "No items match the selected filters."
                : "No lost or found items have been reported yet."}
            </p>
            {hasActiveFilters && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleClearFilters}
              >
                Clear Filters
              </button>
            )}
          </div>
        )}

        {!loading && !error && items.length > 0 && (
          <section className="items-grid" aria-label="Items list">
            {items.map((item) => (
              <ItemCard
                key={item.id}
                item={item}
                onSelectItem={onSelectItem}
              />
            ))}
          </section>
        )}
      </div>
    </main>
  );
}
