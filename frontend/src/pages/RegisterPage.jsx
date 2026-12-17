import { useState } from "react";
import { useAuth } from "../context/AuthContext.jsx";

const INITIAL_FORM = {
  fullName: "",
  email: "",
  password: "",
  confirmPassword: "",
};

function validateRegistration(values) {
  const errors = {};
  const fullName = values.fullName.trim();
  const email = values.email.trim();

  if (!fullName) {
    errors.fullName = "Full name is required.";
  } else if (fullName.length > 120) {
    errors.fullName = "Full name must be 120 characters or fewer.";
  }

  if (!email) {
    errors.email = "Email is required.";
  } else if (email.length > 255) {
    errors.email = "Email must be 255 characters or fewer.";
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = "Please enter a valid email address.";
  }

  if (!values.password) {
    errors.password = "Password is required.";
  } else if (!values.password.trim()) {
    errors.password = "Password cannot be blank.";
  } else if (values.password.length < 8) {
    errors.password = "Password must be at least 8 characters.";
  } else if (values.password.length > 128) {
    errors.password = "Password must be 128 characters or fewer.";
  }

  if (!values.confirmPassword) {
    errors.confirmPassword = "Please confirm your password.";
  } else if (values.confirmPassword !== values.password) {
    errors.confirmPassword = "Passwords do not match.";
  }

  return errors;
}

export default function RegisterPage({ onNavigate }) {
  const { register } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState(null);
  const [registeredUser, setRegisteredUser] = useState(null);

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

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;

    const errors = validateRegistration(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setApiError(null);

    try {
      const created = await register(
        form.fullName.trim(),
        form.email.trim(),
        form.password
      );
      setRegisteredUser(created);
      setForm(INITIAL_FORM);
      setFieldErrors({});
    } catch (err) {
      setApiError(err.message || "Could not create account.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="section report-page">
      <div className="container auth-container">
        <div className="browse-header">
          <h1>Create a Student Account</h1>
          <p>
            Register as an AIU student to report lost/found items and submit
            claims.
          </p>
        </div>

        {registeredUser ? (
          <div className="state-box state-success" role="status">
            <h2>Registration Successful</h2>
            <p>
              Account created for <strong>{registeredUser.full_name}</strong> (
              {registeredUser.email}). You can now sign in with your password.
            </p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate("login")}
            >
              Go to Login
            </button>
          </div>
        ) : (
          <form className="card form-card" onSubmit={handleSubmit} noValidate>
            {apiError && (
              <div className="state-box state-error form-alert" role="alert">
                <p>{apiError}</p>
              </div>
            )}

            <div className="form-field">
              <label htmlFor="register-full-name">
                Full Name <span aria-hidden="true">*</span>
              </label>
              <input
                id="register-full-name"
                name="fullName"
                type="text"
                autoComplete="name"
                maxLength={120}
                required
                value={form.fullName}
                onChange={handleChange}
                placeholder="e.g., Amina Ali"
                aria-invalid={Boolean(fieldErrors.fullName)}
                aria-describedby={
                  fieldErrors.fullName ? "register-full-name-error" : undefined
                }
              />
              {fieldErrors.fullName && (
                <span id="register-full-name-error" className="field-error">
                  {fieldErrors.fullName}
                </span>
              )}
            </div>

            <div className="form-field">
              <label htmlFor="register-email">
                Email <span aria-hidden="true">*</span>
              </label>
              <input
                id="register-email"
                name="email"
                type="email"
                autoComplete="email"
                maxLength={255}
                required
                value={form.email}
                onChange={handleChange}
                placeholder="e.g., amina@aiu.edu"
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={
                  fieldErrors.email ? "register-email-error" : undefined
                }
              />
              {fieldErrors.email && (
                <span id="register-email-error" className="field-error">
                  {fieldErrors.email}
                </span>
              )}
            </div>

            <div className="form-field">
              <label htmlFor="register-password">
                Password <span aria-hidden="true">*</span>
              </label>
              <input
                id="register-password"
                name="password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
                value={form.password}
                onChange={handleChange}
                placeholder="At least 8 characters"
                aria-invalid={Boolean(fieldErrors.password)}
                aria-describedby={
                  fieldErrors.password ? "register-password-error" : undefined
                }
              />
              {fieldErrors.password && (
                <span id="register-password-error" className="field-error">
                  {fieldErrors.password}
                </span>
              )}
            </div>

            <div className="form-field">
              <label htmlFor="register-confirm-password">
                Confirm Password <span aria-hidden="true">*</span>
              </label>
              <input
                id="register-confirm-password"
                name="confirmPassword"
                type="password"
                autoComplete="new-password"
                maxLength={128}
                required
                value={form.confirmPassword}
                onChange={handleChange}
                placeholder="Re-enter your password"
                aria-invalid={Boolean(fieldErrors.confirmPassword)}
                aria-describedby={
                  fieldErrors.confirmPassword
                    ? "register-confirm-password-error"
                    : undefined
                }
              />
              {fieldErrors.confirmPassword && (
                <span
                  id="register-confirm-password-error"
                  className="field-error"
                >
                  {fieldErrors.confirmPassword}
                </span>
              )}
            </div>

            <div className="form-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting}
              >
                {submitting ? "Creating Account..." : "Create Account"}
              </button>
            </div>

            <p className="auth-switch">
              Already have an account?{" "}
              <button
                type="button"
                className="link-btn"
                onClick={() => onNavigate("login")}
              >
                Sign in
              </button>
            </p>
          </form>
        )}
      </div>
    </main>
  );
}
