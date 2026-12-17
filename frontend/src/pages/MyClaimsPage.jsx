import { useEffect, useState } from "react";
import { TYPE_CLASS } from "../components/ItemCard.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { fetchItemById, fetchMyClaims } from "../services/itemsService.js";

const STATUS_FILTERS = [
  { value: "", label: "All" },
  { value: "PENDING", label: "Pending" },
  { value: "APPROVED", label: "Approved" },
  { value: "REJECTED", label: "Rejected" },
];

const CLAIM_STATUS_CLASS = {
  PENDING: "badge-pending",
  APPROVED: "badge-approved",
  REJECTED: "badge-rejected",
};

function formatDateTime(isoString) {
  if (!isoString) return "Unknown";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function MyClaimsPage({ onNavigate }) {
  const { isAuthenticated, loadingAuth } = useAuth();
  const [claims, setClaims] = useState([]);
  const [itemsById, setItemsById] = useState({});
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    if (loadingAuth) return;
    if (!isAuthenticated) {
      setClaims([]);
      setItemsById({});
      setLoading(false);
      return;
    }

    const controller = new AbortController();

    async function loadMyClaims() {
      setLoading(true);
      setError(null);

      try {
        const claimsData = await fetchMyClaims({
          status: statusFilter,
          signal: controller.signal,
        });
        const list = Array.isArray(claimsData) ? claimsData : [];
        setClaims(list);

        // ClaimResponse includes item_id only; fetch item details for title & item_type.
        const uniqueItemIds = [...new Set(list.map((c) => c.item_id))];
        if (uniqueItemIds.length > 0) {
          const results = await Promise.allSettled(
            uniqueItemIds.map((id) =>
              fetchItemById(id, { signal: controller.signal })
            )
          );
          if (!controller.signal.aborted) {
            const nextMap = {};
            results.forEach((result, index) => {
              if (result.status === "fulfilled" && result.value) {
                nextMap[uniqueItemIds[index]] = result.value;
              }
            });
            setItemsById(nextMap);
          }
        } else {
          setItemsById({});
        }
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load your claims.");
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadMyClaims();
    return () => controller.abort();
  }, [loadingAuth, isAuthenticated, statusFilter, reloadCount]);

  function handleRefresh() {
    setReloadCount((c) => c + 1);
  }

  if (loadingAuth) {
    return (
      <main className="section review-page">
        <div className="container">
          <div className="state-box" role="status" aria-live="polite">
            <p>Checking your session...</p>
          </div>
        </div>
      </main>
    );
  }

  if (!isAuthenticated) {
    return (
      <main className="section review-page">
        <div className="container">
          <div className="state-box">
            <h2>Sign In Required</h2>
            <p>Please sign in to view the claims you have submitted.</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate("login")}
            >
              Go to Login
            </button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="section review-page">
      <div className="container">
        <div className="review-header">
          <div>
            <h1>My Claims</h1>
            <p>Track the review status of claims you have submitted.</p>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleRefresh}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div
          className="status-tabs"
          role="group"
          aria-label="Filter my claims by status"
        >
          {STATUS_FILTERS.map((filter) => {
            const isActive = statusFilter === filter.value;
            return (
              <button
                key={filter.label}
                type="button"
                className={`status-tab ${isActive ? "active" : ""}`}
                aria-pressed={isActive}
                onClick={() => setStatusFilter(filter.value)}
              >
                {filter.label}
              </button>
            );
          })}
        </div>

        {loading && (
          <div className="state-box" role="status" aria-live="polite">
            <p>Loading your claims...</p>
          </div>
        )}

        {!loading && error && (
          <div className="state-box state-error" role="alert">
            <p>Could not load your claims: {error}</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleRefresh}
            >
              Retry
            </button>
          </div>
        )}

        {!loading && !error && claims.length === 0 && (
          <div className="state-box">
            <p>
              {statusFilter
                ? `You have no ${statusFilter.toLowerCase()} claims.`
                : "You have not submitted any claims yet."}
            </p>
            {statusFilter ? (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStatusFilter("")}
              >
                Show All Claims
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onNavigate("browse")}
              >
                Browse Found Items
              </button>
            )}
          </div>
        )}

        {!loading && !error && claims.length > 0 && (
          <section className="claims-list" aria-label="My submitted claims">
            {claims.map((claim) => {
              const relatedItem = itemsById[claim.item_id];
              const claimBadgeClass =
                CLAIM_STATUS_CLASS[claim.status] || "badge-neutral";
              const itemTypeClass =
                TYPE_CLASS[relatedItem?.item_type] || "badge-neutral";

              return (
                <article key={claim.id} className="card claim-card">
                  <div className="claim-card-header">
                    <div>
                      <h2 className="claim-claimant">
                        {relatedItem ? relatedItem.title : "Item details unavailable"}
                      </h2>
                      <div className="badges-row" style={{ marginTop: "0.35rem" }}>
                        {relatedItem && (
                          <span className={`badge ${itemTypeClass}`}>
                            {relatedItem.item_type}
                          </span>
                        )}
                        <span className={`badge ${claimBadgeClass}`}>
                          {claim.status}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="claim-proof">
                    <span className="claim-label">Your Proof of Ownership</span>
                    <p>{claim.proof_description}</p>
                  </div>

                  {claim.reviewer_note && (
                    <div className="claim-proof">
                      <span className="claim-label">Reviewer Note</span>
                      <p>{claim.reviewer_note}</p>
                    </div>
                  )}

                  <dl className="item-meta claim-meta">
                    <div>
                      <dt>Claimant</dt>
                      <dd>{claim.claimant_name}</dd>
                    </div>
                    <div>
                      <dt>Contact</dt>
                      <dd>{claim.claimant_contact}</dd>
                    </div>
                    <div>
                      <dt>Submitted</dt>
                      <dd>{formatDateTime(claim.created_at)}</dd>
                    </div>
                  </dl>
                </article>
              );
            })}
          </section>
        )}
      </div>
    </main>
  );
}
