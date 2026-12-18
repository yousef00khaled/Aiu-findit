import { useEffect, useState } from "react";
import {
  formatEventDate,
  STATUS_CLASS,
  TYPE_CLASS,
} from "../components/ItemCard.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { createClaim, fetchItemById } from "../services/itemsService.js";

const INITIAL_CLAIM_FORM = {
  claimantName: "",
  claimantContact: "",
  proofDescription: "",
};

function validateClaimForm(values) {
  const errors = {};
  const name = values.claimantName.trim();
  const contact = values.claimantContact.trim();
  const proof = values.proofDescription.trim();

  if (!name) {
    errors.claimantName = "Your name is required.";
  } else if (name.length > 120) {
    errors.claimantName = "Name must be 120 characters or fewer.";
  }

  if (!contact) {
    errors.claimantContact = "Email or phone contact is required.";
  } else if (contact.length > 200) {
    errors.claimantContact = "Contact must be 200 characters or fewer.";
  }

  if (!proof) {
    errors.proofDescription = "Proof description is required.";
  }

  return errors;
}

function getIneligibleReason(item) {
  if (item.item_type === "LOST") {
    return "Claims can only be submitted for FOUND items. This report is for a LOST item.";
  }
  if (item.status === "CLAIMED") {
    return "This item already has an approved claim in progress and is no longer accepting new claims.";
  }
  if (item.status === "RETURNED") {
    return "This item has already been marked as returned to its owner.";
  }
  return "This item is not currently eligible for claims.";
}

export default function ItemDetailsPage({ itemId, onBack, onNavigate }) {
  const { isAuthenticated, loadingAuth } = useAuth();
  const [item, setItem] = useState(null);
  const [imageError, setImageError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadCount, setReloadCount] = useState(0);

  const [claimForm, setClaimForm] = useState(INITIAL_CLAIM_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [claimError, setClaimError] = useState(null);
  const [submittedClaim, setSubmittedClaim] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadItem() {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchItemById(itemId, { signal: controller.signal });
        setItem(data);
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load item details.");
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadItem();
    return () => controller.abort();
  }, [itemId, reloadCount]);

  useEffect(() => {
    setImageError(false);
  }, [item?.image_url]);

  function handleClaimChange(event) {
    const { name, value } = event.target;
    setClaimForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  }

  async function handleClaimSubmit(event) {
    event.preventDefault();
    if (submitting) return;

    const errors = validateClaimForm(claimForm);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setClaimError(null);

    try {
      const created = await createClaim(itemId, {
        claimant_name: claimForm.claimantName.trim(),
        claimant_contact: claimForm.claimantContact.trim(),
        proof_description: claimForm.proofDescription.trim(),
      });
      setSubmittedClaim(created);
      setClaimForm(INITIAL_CLAIM_FORM);
      setFieldErrors({});
    } catch (err) {
      setClaimError(err.message || "Could not submit claim.");
    } finally {
      setSubmitting(false);
    }
  }

  const isEligible =
    item && item.item_type === "FOUND" && item.status === "OPEN";

  return (
    <main className="section details-page">
      <div className="container details-container">
        <div className="details-topbar">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onBack}
          >
            &larr; Back to Browse
          </button>
        </div>

        {loading && (
          <div className="state-box" role="status" aria-live="polite">
            <p>Loading item details...</p>
          </div>
        )}

        {!loading && error && (
          <div className="state-box state-error" role="alert">
            <p>Could not load item: {error}</p>
            <div className="hero-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setReloadCount((c) => c + 1)}
              >
                Retry
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={onBack}
              >
                Back to Browse
              </button>
            </div>
          </div>
        )}

        {!loading && !error && item && (
          <div className="details-stack">
            <article className="card details-card">
              {item.image_url && !imageError ? (
                <div className="item-image-container details-image-container">
                  <img
                    src={item.image_url}
                    alt={`${item.title} (${(item.item_type || "item").toLowerCase()} item)`}
                    className="item-image"
                    onError={() => setImageError(true)}
                  />
                </div>
              ) : (
                <div
                  className="item-image-placeholder details-image"
                  aria-label="Item image placeholder"
                >
                  <span>
                    {item.image_key
                      ? "Image preview unavailable"
                      : "No image provided"}
                  </span>
                </div>
              )}

              <div className="badges-row">
                <span
                  className={`badge ${TYPE_CLASS[item.item_type] || "badge-neutral"}`}
                >
                  {item.item_type}
                </span>
                <span
                  className={`badge ${STATUS_CLASS[item.status] || "badge-neutral"}`}
                >
                  {item.status}
                </span>
              </div>

              <h1>{item.title}</h1>
              <p className="details-description">{item.description}</p>

              <dl className="item-meta details-meta">
                <div>
                  <dt>Location</dt>
                  <dd>{item.location}</dd>
                </div>
                <div>
                  <dt>Event Date</dt>
                  <dd>{formatEventDate(item.event_date)}</dd>
                </div>
              </dl>
            </article>

            <section className="claim-section" aria-label="Claim this item">
              {submittedClaim ? (
                <div className="state-box state-success" role="status">
                  <h2>Claim Submitted</h2>
                  <p>
                    Thank you, <strong>{submittedClaim.claimant_name}</strong>.
                    Your claim is currently{" "}
                    <strong>{submittedClaim.status}</strong> and will be
                    reviewed by campus staff.
                  </p>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={onBack}
                  >
                    Back to Browse
                  </button>
                </div>
              ) : !isEligible ? (
                <div className="state-box info-box">
                  <h2>Claims Unavailable</h2>
                  <p>{getIneligibleReason(item)}</p>
                </div>
              ) : loadingAuth ? (
                <div className="state-box" role="status" aria-live="polite">
                  <p>Checking authentication status...</p>
                </div>
              ) : !isAuthenticated ? (
                <div className="state-box info-box">
                  <h2>Sign in to submit a claim</h2>
                  <p>
                    You must be signed in with your AIU account to submit an
                    ownership claim for this item.
                  </p>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => onNavigate?.("login")}
                  >
                    Go to Login
                  </button>
                </div>
              ) : (
                <form
                  className="card form-card"
                  onSubmit={handleClaimSubmit}
                  noValidate
                >
                  <div>
                    <h2>Submit a Claim</h2>
                    <p className="claim-subtitle">
                      Think this item belongs to you? Provide your contact info
                      and proof of ownership.
                    </p>
                  </div>

                  {claimError && (
                    <div
                      className="state-box state-error form-alert"
                      role="alert"
                    >
                      <p>{claimError}</p>
                    </div>
                  )}

                  <div className="form-grid">
                    <div className="form-field">
                      <label htmlFor="claimant-name">
                        Claimant Name <span aria-hidden="true">*</span>
                      </label>
                      <input
                        id="claimant-name"
                        name="claimantName"
                        type="text"
                        maxLength={120}
                        required
                        value={claimForm.claimantName}
                        onChange={handleClaimChange}
                        placeholder="e.g., Amina Ali"
                        aria-invalid={Boolean(fieldErrors.claimantName)}
                        aria-describedby={
                          fieldErrors.claimantName
                            ? "claimant-name-error"
                            : undefined
                        }
                      />
                      {fieldErrors.claimantName && (
                        <span id="claimant-name-error" className="field-error">
                          {fieldErrors.claimantName}
                        </span>
                      )}
                    </div>

                    <div className="form-field">
                      <label htmlFor="claimant-contact">
                        Contact (Email or Phone){" "}
                        <span aria-hidden="true">*</span>
                      </label>
                      <input
                        id="claimant-contact"
                        name="claimantContact"
                        type="text"
                        maxLength={200}
                        required
                        value={claimForm.claimantContact}
                        onChange={handleClaimChange}
                        placeholder="e.g., amina@aiu.edu"
                        aria-invalid={Boolean(fieldErrors.claimantContact)}
                        aria-describedby={
                          fieldErrors.claimantContact
                            ? "claimant-contact-error"
                            : undefined
                        }
                      />
                      {fieldErrors.claimantContact && (
                        <span
                          id="claimant-contact-error"
                          className="field-error"
                        >
                          {fieldErrors.claimantContact}
                        </span>
                      )}
                    </div>

                    <div className="form-field form-field-full">
                      <label htmlFor="proof-description">
                        Proof of Ownership <span aria-hidden="true">*</span>
                      </label>
                      <textarea
                        id="proof-description"
                        name="proofDescription"
                        rows={4}
                        required
                        value={claimForm.proofDescription}
                        onChange={handleClaimChange}
                        placeholder="Describe unique details, contents, stickers, or serial number..."
                        aria-invalid={Boolean(fieldErrors.proofDescription)}
                        aria-describedby={
                          fieldErrors.proofDescription
                            ? "proof-description-error"
                            : undefined
                        }
                      />
                      {fieldErrors.proofDescription && (
                        <span
                          id="proof-description-error"
                          className="field-error"
                        >
                          {fieldErrors.proofDescription}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="form-actions">
                    <button
                      type="submit"
                      className="btn btn-primary"
                      disabled={submitting}
                    >
                      {submitting ? "Submitting Claim..." : "Submit Claim"}
                    </button>
                  </div>
                </form>
              )}
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
