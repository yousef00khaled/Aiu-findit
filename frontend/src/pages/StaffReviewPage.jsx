import { useEffect, useState } from "react";
import { fetchClaims, reviewClaim } from "../services/itemsService.js";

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

export default function StaffReviewPage() {
  const [claims, setClaims] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadCount, setReloadCount] = useState(0);

  const [notesByClaimId, setNotesByClaimId] = useState({});
  const [pendingConfirmation, setPendingConfirmation] = useState(null);
  const [reviewingClaimId, setReviewingClaimId] = useState(null);
  const [reviewSuccess, setReviewSuccess] = useState(null);
  const [reviewError, setReviewError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadClaims() {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchClaims({
          status: statusFilter,
          signal: controller.signal,
        });
        setClaims(Array.isArray(data) ? data : []);
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load claims.");
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadClaims();
    return () => controller.abort();
  }, [statusFilter, reloadCount]);

  function handleRefresh() {
    setReloadCount((c) => c + 1);
  }

  function handleNoteChange(claimId, value) {
    setNotesByClaimId((prev) => ({ ...prev, [claimId]: value }));
  }

  async function handleConfirmReview(claim, decision) {
    if (reviewingClaimId) return;

    setReviewingClaimId(claim.id);
    setReviewError(null);
    setReviewSuccess(null);

    try {
      const updated = await reviewClaim(claim.id, {
        status: decision,
        reviewerNote: notesByClaimId[claim.id] || "",
      });
      setPendingConfirmation(null);
      setNotesByClaimId((prev) => {
        const next = { ...prev };
        delete next[claim.id];
        return next;
      });
      setReviewSuccess(
        updated.status === "APPROVED"
          ? `Approved claim from ${claim.claimant_name}. Competing pending claims for this item (if any) were automatically rejected.`
          : `Rejected claim from ${claim.claimant_name}.`
      );
      setReloadCount((c) => c + 1);
    } catch (err) {
      setReviewError(err.message || "Could not process claim review.");
    } finally {
      setReviewingClaimId(null);
    }
  }

  return (
    <main className="section review-page">
      <div className="container">
        <div className="review-header">
          <div>
            <h1>Staff Claim Review</h1>
            <p>
              Monitor and review submitted ownership claims across campus
              (newest first).
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleRefresh}
            disabled={loading || Boolean(reviewingClaimId)}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div
          className="status-tabs"
          role="group"
          aria-label="Filter claims by status"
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

        {reviewSuccess && (
          <div className="state-box state-success review-banner" role="status">
            <p>{reviewSuccess}</p>
          </div>
        )}

        {reviewError && (
          <div className="state-box state-error review-banner" role="alert">
            <p>Review failed: {reviewError}</p>
          </div>
        )}

        {loading && (
          <div className="state-box" role="status" aria-live="polite">
            <p>Loading claims...</p>
          </div>
        )}

        {!loading && error && (
          <div className="state-box state-error" role="alert">
            <p>Could not load claims: {error}</p>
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
                ? `No ${statusFilter.toLowerCase()} claims found.`
                : "No claims have been submitted yet."}
            </p>
            {statusFilter && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStatusFilter("")}
              >
                Show All Claims
              </button>
            )}
          </div>
        )}

        {!loading && !error && claims.length > 0 && (
          <section className="claims-list" aria-label="Submitted claims">
            {claims.map((claim) => {
              const badgeClass =
                CLAIM_STATUS_CLASS[claim.status] || "badge-neutral";
              const isPending = claim.status === "PENDING";
              const isConfirming =
                pendingConfirmation &&
                pendingConfirmation.claimId === claim.id;
              const isProcessing = reviewingClaimId === claim.id;
              const anyProcessing = Boolean(reviewingClaimId);

              return (
                <article key={claim.id} className="card claim-card">
                  <div className="claim-card-header">
                    <div>
                      <h2 className="claim-claimant">{claim.claimant_name}</h2>
                      <p className="claim-contact">{claim.claimant_contact}</p>
                    </div>
                    <span className={`badge ${badgeClass}`}>
                      {claim.status}
                    </span>
                  </div>

                  <div className="claim-proof">
                    <span className="claim-label">Proof of Ownership</span>
                    <p>{claim.proof_description}</p>
                  </div>

                  {!isPending && claim.reviewer_note && (
                    <div className="claim-proof">
                      <span className="claim-label">Reviewer Note</span>
                      <p>{claim.reviewer_note}</p>
                    </div>
                  )}

                  <dl className="item-meta claim-meta">
                    <div>
                      <dt>Item ID</dt>
                      <dd className="mono-id">{claim.item_id}</dd>
                    </div>
                    <div>
                      <dt>Submitted</dt>
                      <dd>{formatDateTime(claim.created_at)}</dd>
                    </div>
                  </dl>

                  {isPending && (
                    <div className="claim-review-box">
                      <div className="form-field">
                        <label htmlFor={`note-${claim.id}`}>
                          Reviewer Note (optional)
                        </label>
                        <input
                          id={`note-${claim.id}`}
                          type="text"
                          maxLength={1000}
                          value={notesByClaimId[claim.id] || ""}
                          onChange={(e) =>
                            handleNoteChange(claim.id, e.target.value)
                          }
                          placeholder="Add an optional staff note..."
                          disabled={anyProcessing}
                        />
                      </div>

                      {isConfirming ? (
                        <div className="confirm-box" role="region" aria-label="Confirm claim decision">
                          <p>
                            {pendingConfirmation.decision === "APPROVED"
                              ? "Confirm approval? This will mark the item as CLAIMED and reject any other pending claims for it."
                              : "Confirm rejection? The item will remain OPEN for other claims."}
                          </p>
                          <div className="claim-actions">
                            <button
                              type="button"
                              className={`btn btn-sm ${
                                pendingConfirmation.decision === "APPROVED"
                                  ? "btn-approve"
                                  : "btn-reject"
                              }`}
                              disabled={anyProcessing}
                              onClick={() =>
                                handleConfirmReview(
                                  claim,
                                  pendingConfirmation.decision
                                )
                              }
                            >
                              {isProcessing
                                ? "Processing..."
                                : pendingConfirmation.decision === "APPROVED"
                                  ? "Confirm Approve"
                                  : "Confirm Reject"}
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              disabled={anyProcessing}
                              onClick={() => setPendingConfirmation(null)}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="claim-actions">
                          <button
                            type="button"
                            className="btn btn-approve btn-sm"
                            disabled={anyProcessing}
                            onClick={() =>
                              setPendingConfirmation({
                                claimId: claim.id,
                                decision: "APPROVED",
                              })
                            }
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            className="btn btn-reject btn-sm"
                            disabled={anyProcessing}
                            onClick={() =>
                              setPendingConfirmation({
                                claimId: claim.id,
                                decision: "REJECTED",
                              })
                            }
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </section>
        )}
      </div>
    </main>
  );
}
