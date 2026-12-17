import { useEffect, useRef, useState } from "react";
import { createItem, uploadItemImage } from "../services/itemsService.js";

const MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024;
const ALLOWED_IMAGE_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
]);

const INITIAL_FORM = {
  title: "",
  description: "",
  itemType: "",
  location: "",
  eventDate: "",
};

function validateForm(values) {
  const errors = {};
  const trimmedTitle = values.title.trim();
  const trimmedDescription = values.description.trim();
  const trimmedLocation = values.location.trim();

  if (!trimmedTitle) {
    errors.title = "Title is required.";
  } else if (trimmedTitle.length > 150) {
    errors.title = "Title must be 150 characters or fewer.";
  }

  if (!trimmedDescription) {
    errors.description = "Description is required.";
  }

  if (values.itemType !== "LOST" && values.itemType !== "FOUND") {
    errors.itemType = "Please select LOST or FOUND.";
  }

  if (!trimmedLocation) {
    errors.location = "Location is required.";
  } else if (trimmedLocation.length > 200) {
    errors.location = "Location must be 200 characters or fewer.";
  }

  if (!values.eventDate) {
    errors.eventDate = "Date is required.";
  }

  return errors;
}

function validateImageFile(file) {
  if (!file) return null;
  if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
    return "Only JPEG, PNG, and WebP images are allowed.";
  }
  if (file.size <= 0) {
    return "Selected image file is empty.";
  }
  if (file.size > MAX_IMAGE_SIZE_BYTES) {
    return "Image must be 5 MB or smaller.";
  }
  return null;
}

export default function ReportItemPage({ onNavigate }) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [uploadedImageKey, setUploadedImageKey] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState(null);
  const [createdItem, setCreatedItem] = useState(null);
  const fileInputRef = useRef(null);

  // Create and clean up local object URLs whenever selectedFile changes or on unmount.
  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }

    const objectUrl = URL.createObjectURL(selectedFile);
    setPreviewUrl(objectUrl);

    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [selectedFile]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0] || null;
    // Invalidate any previously uploaded key whenever the user changes the file.
    setUploadedImageKey(null);
    setApiError(null);

    if (!file) {
      setSelectedFile(null);
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next.image;
        return next;
      });
      return;
    }

    const fileError = validateImageFile(file);
    if (fileError) {
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setFieldErrors((prev) => ({ ...prev, image: fileError }));
      return;
    }

    setSelectedFile(file);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.image;
      return next;
    });
  }

  function handleRemoveImage() {
    setSelectedFile(null);
    setUploadedImageKey(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.image;
      return next;
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;

    const errors = validateForm(form);
    const imageError = validateImageFile(selectedFile);
    if (imageError) {
      errors.image = imageError;
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setApiError(null);

    try {
      let imageKey = uploadedImageKey;

      // Step 1: Upload the image first if selected and not already uploaded.
      // Note: If the upload succeeds but item creation fails and the user leaves
      // the page, the uploaded S3 object may remain orphaned until a future
      // cleanup/lifecycle job removes unreferenced keys.
      if (selectedFile && !imageKey) {
        const uploadResult = await uploadItemImage(selectedFile);
        imageKey = uploadResult.image_key;
        setUploadedImageKey(imageKey);
      }

      // Step 2: Create the item using the returned image_key (or null if none).
      const created = await createItem({
        title: form.title.trim(),
        description: form.description.trim(),
        item_type: form.itemType,
        location: form.location.trim(),
        event_date: form.eventDate,
        image_key: imageKey || null,
      });

      setCreatedItem(created);
      setForm(INITIAL_FORM);
      setSelectedFile(null);
      setUploadedImageKey(null);
      setFieldErrors({});
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    } catch (err) {
      setApiError(err.message || "Could not submit item report.");
    } finally {
      setSubmitting(false);
    }
  }

  function handleReportAnother() {
    setCreatedItem(null);
    setApiError(null);
    setFieldErrors({});
    setSelectedFile(null);
    setUploadedImageKey(null);
    setForm(INITIAL_FORM);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  return (
    <main className="section report-page">
      <div className="container report-container">
        <div className="browse-header">
          <h1>Report a Lost or Found Item</h1>
          <p>Provide clear details to help match the item with its owner.</p>
        </div>

        {createdItem ? (
          <div className="state-box state-success" role="status">
            <h2>Item Report Submitted</h2>
            <p>
              <strong>{createdItem.title}</strong> has been reported as{" "}
              <strong>{createdItem.item_type}</strong> (status:{" "}
              <strong>{createdItem.status}</strong>).
            </p>
            <div className="hero-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onNavigate("browse")}
              >
                Browse Items
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleReportAnother}
              >
                Report Another Item
              </button>
            </div>
          </div>
        ) : (
          <form className="card form-card" onSubmit={handleSubmit} noValidate>
            {apiError && (
              <div className="state-box state-error form-alert" role="alert">
                <p>{apiError}</p>
              </div>
            )}

            <div className="form-grid">
              <div className="form-field form-field-full">
                <label htmlFor="item-title">
                  Title <span aria-hidden="true">*</span>
                </label>
                <input
                  id="item-title"
                  name="title"
                  type="text"
                  maxLength={150}
                  required
                  value={form.title}
                  onChange={handleChange}
                  placeholder="e.g., Black Backpack"
                  aria-invalid={Boolean(fieldErrors.title)}
                  aria-describedby={
                    fieldErrors.title ? "item-title-error" : undefined
                  }
                />
                {fieldErrors.title && (
                  <span id="item-title-error" className="field-error">
                    {fieldErrors.title}
                  </span>
                )}
              </div>

              <div className="form-field">
                <label htmlFor="item-type">
                  Report Type <span aria-hidden="true">*</span>
                </label>
                <select
                  id="item-type"
                  name="itemType"
                  required
                  value={form.itemType}
                  onChange={handleChange}
                  aria-invalid={Boolean(fieldErrors.itemType)}
                  aria-describedby={
                    fieldErrors.itemType ? "item-type-error" : undefined
                  }
                >
                  <option value="">Select type</option>
                  <option value="LOST">Lost</option>
                  <option value="FOUND">Found</option>
                </select>
                {fieldErrors.itemType && (
                  <span id="item-type-error" className="field-error">
                    {fieldErrors.itemType}
                  </span>
                )}
              </div>

              <div className="form-field">
                <label htmlFor="item-event-date">
                  Date Lost or Found <span aria-hidden="true">*</span>
                </label>
                <input
                  id="item-event-date"
                  name="eventDate"
                  type="date"
                  required
                  value={form.eventDate}
                  onChange={handleChange}
                  aria-invalid={Boolean(fieldErrors.eventDate)}
                  aria-describedby={
                    fieldErrors.eventDate ? "item-event-date-error" : undefined
                  }
                />
                {fieldErrors.eventDate && (
                  <span id="item-event-date-error" className="field-error">
                    {fieldErrors.eventDate}
                  </span>
                )}
              </div>

              <div className="form-field form-field-full">
                <label htmlFor="item-location">
                  Campus Location <span aria-hidden="true">*</span>
                </label>
                <input
                  id="item-location"
                  name="location"
                  type="text"
                  maxLength={200}
                  required
                  value={form.location}
                  onChange={handleChange}
                  placeholder="e.g., Library, 2nd floor"
                  aria-invalid={Boolean(fieldErrors.location)}
                  aria-describedby={
                    fieldErrors.location ? "item-location-error" : undefined
                  }
                />
                {fieldErrors.location && (
                  <span id="item-location-error" className="field-error">
                    {fieldErrors.location}
                  </span>
                )}
              </div>

              <div className="form-field form-field-full">
                <label htmlFor="item-description">
                  Description <span aria-hidden="true">*</span>
                </label>
                <textarea
                  id="item-description"
                  name="description"
                  rows={4}
                  required
                  value={form.description}
                  onChange={handleChange}
                  placeholder="Describe color, brand, distinguishing marks, or contents..."
                  aria-invalid={Boolean(fieldErrors.description)}
                  aria-describedby={
                    fieldErrors.description
                      ? "item-description-error"
                      : undefined
                  }
                />
                {fieldErrors.description && (
                  <span id="item-description-error" className="field-error">
                    {fieldErrors.description}
                  </span>
                )}
              </div>

              <div className="form-field form-field-full">
                <label htmlFor="item-image">
                  Item Image (optional &mdash; JPEG, PNG, or WebP, max 5 MB)
                </label>
                <input
                  ref={fileInputRef}
                  id="item-image"
                  name="image"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileChange}
                  disabled={submitting}
                  aria-invalid={Boolean(fieldErrors.image)}
                  aria-describedby={
                    fieldErrors.image ? "item-image-error" : undefined
                  }
                />
                {fieldErrors.image && (
                  <span id="item-image-error" className="field-error">
                    {fieldErrors.image}
                  </span>
                )}

                {previewUrl && selectedFile && (
                  <div className="image-preview-box">
                    <img
                      src={previewUrl}
                      alt="Selected item preview"
                      className="image-preview-img"
                    />
                    <div className="image-preview-meta">
                      <span>{selectedFile.name}</span>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={handleRemoveImage}
                        disabled={submitting}
                      >
                        Remove Image
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="form-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting}
              >
                {submitting ? "Submitting..." : "Submit Report"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => onNavigate("browse")}
                disabled={submitting}
              >
                Cancel
              </button>
            </div>
          </form>
        )}
      </div>
    </main>
  );
}
