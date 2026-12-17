import { useState } from "react";
import { useAuth } from "../context/AuthContext.jsx";

const INITIAL_FORM = {
  email: "",
  password: "",
};

function validateLogin(values) {
  const errors = {};
  const email = values.email.trim();

  if (!email) {
    errors.email = "Email is required.";
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = "Please enter a valid email address.";
  }

  if (!values.password) {
    errors.password = "Password is required.";
  }

  return errors;
}

export default function LoginPage({ onLoginSuccess, onNavigate }) {
  const { login } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState(null);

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

    const errors = validateLogin(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setApiError(null);

    try {
      const loggedInUser = await login(form.email.trim(), form.password);
      setForm(INITIAL_FORM);
      if (onLoginSuccess) {
        onLoginSuccess(loggedInUser);
      }
    } catch (err) {
      setApiError(err.message || "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="section report-page">
      <div className="container auth-container">
        <div className="browse-header">
          <h1>Sign In to AIU FindIt</h1>
          <p>Log in with your AIU account to report items or submit claims.</p>
        </div>

        <form className="card form-card" onSubmit={handleSubmit} noValidate>
          {apiError && (
            <div className="state-box state-error form-alert" role="alert">
              <p>{apiError}</p>
            </div>
          )}

          <div className="form-field">
            <label htmlFor="login-email">
              Email <span aria-hidden="true">*</span>
            </label>
            <input
              id="login-email"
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
                fieldErrors.email ? "login-email-error" : undefined
              }
            />
            {fieldErrors.email && (
              <span id="login-email-error" className="field-error">
                {fieldErrors.email}
              </span>
            )}
          </div>

          <div className="form-field">
            <label htmlFor="login-password">
              Password <span aria-hidden="true">*</span>
            </label>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              maxLength={128}
              required
              value={form.password}
              onChange={handleChange}
              placeholder="Enter your password"
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby={
                fieldErrors.password ? "login-password-error" : undefined
              }
            />
            {fieldErrors.password && (
              <span id="login-password-error" className="field-error">
                {fieldErrors.password}
              </span>
            )}
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
            >
              {submitting ? "Signing In..." : "Sign In"}
            </button>
          </div>

          <p className="auth-switch">
            Don&apos;t have an account?{" "}
            <button
              type="button"
              className="link-btn"
              onClick={() => onNavigate("register")}
            >
              Create a student account
            </button>
          </p>
        </form>
      </div>
    </main>
  );
}
