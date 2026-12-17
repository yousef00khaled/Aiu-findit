import { useAuth } from "../context/AuthContext.jsx";

function formatRoleLabel(role) {
  if (role === "STAFF") return "Staff";
  if (role === "STUDENT") return "Student";
  return role || "";
}

export default function Navbar({ currentPage, onNavigate }) {
  const { user, isAuthenticated, isStaff, logout } = useAuth();

  function handleLogout() {
    logout();
    onNavigate("home");
  }

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <button
          type="button"
          className="brand brand-btn"
          onClick={() => onNavigate("home")}
        >
          <span className="brand-badge">AF</span>
          <span>AIU FindIt</span>
        </button>

        <nav aria-label="Main navigation" className="navbar-nav">
          <ul className="nav-links">
            <li>
              <button
                type="button"
                className={`nav-link-btn ${currentPage === "home" ? "active" : ""}`}
                aria-current={currentPage === "home" ? "page" : undefined}
                onClick={() => onNavigate("home")}
              >
                Home
              </button>
            </li>
            <li>
              <button
                type="button"
                className={`nav-link-btn ${currentPage === "browse" ? "active" : ""}`}
                aria-current={currentPage === "browse" ? "page" : undefined}
                onClick={() => onNavigate("browse")}
              >
                Browse Items
              </button>
            </li>

            {isAuthenticated && (
              <>
                <li>
                  <button
                    type="button"
                    className={`nav-link-btn ${currentPage === "report" ? "active" : ""}`}
                    aria-current={currentPage === "report" ? "page" : undefined}
                    onClick={() => onNavigate("report")}
                  >
                    Report Item
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    className={`nav-link-btn ${currentPage === "my-claims" ? "active" : ""}`}
                    aria-current={
                      currentPage === "my-claims" ? "page" : undefined
                    }
                    onClick={() => onNavigate("my-claims")}
                  >
                    My Claims
                  </button>
                </li>
              </>
            )}

            {isStaff && (
              <li>
                <button
                  type="button"
                  className={`nav-link-btn ${currentPage === "review" ? "active" : ""}`}
                  aria-current={currentPage === "review" ? "page" : undefined}
                  onClick={() => onNavigate("review")}
                >
                  Staff Review
                </button>
              </li>
            )}
          </ul>

          <div className="nav-auth">
            {isAuthenticated ? (
              <div className="nav-user">
                <span className="nav-user-name">{user.full_name}</span>
                <span className="nav-role-pill">
                  {formatRoleLabel(user.role)}
                </span>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={handleLogout}
                >
                  Logout
                </button>
              </div>
            ) : (
              <div className="nav-auth-actions">
                <button
                  type="button"
                  className={`nav-link-btn ${currentPage === "login" ? "active" : ""}`}
                  aria-current={currentPage === "login" ? "page" : undefined}
                  onClick={() => onNavigate("login")}
                >
                  Login
                </button>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => onNavigate("register")}
                >
                  Register
                </button>
              </div>
            )}
          </div>
        </nav>
      </div>
    </header>
  );
}
