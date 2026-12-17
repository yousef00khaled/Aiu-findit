import { useEffect, useState } from "react";
import Navbar from "./components/Navbar.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import BrowseItemsPage from "./pages/BrowseItemsPage.jsx";
import ItemDetailsPage from "./pages/ItemDetailsPage.jsx";
import LandingPage from "./pages/LandingPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import MyClaimsPage from "./pages/MyClaimsPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import ReportItemPage from "./pages/ReportItemPage.jsx";
import StaffReviewPage from "./pages/StaffReviewPage.jsx";

const PROTECTED_PAGES = new Set(["report", "my-claims", "review"]);
const GUEST_ONLY_PAGES = new Set(["login", "register"]);

export default function App() {
  const { isAuthenticated, isStaff, loadingAuth } = useAuth();
  const [currentPage, setCurrentPage] = useState("home");
  const [selectedItemId, setSelectedItemId] = useState(null);

  function handleNavigate(page) {
    setSelectedItemId(null);
    setCurrentPage(page);
  }

  function handleLoginSuccess(loggedInUser) {
    if (loggedInUser?.role === "STAFF") {
      handleNavigate("review");
    } else {
      handleNavigate("home");
    }
  }

  useEffect(() => {
    if (loadingAuth) return;

    if (PROTECTED_PAGES.has(currentPage) && !isAuthenticated) {
      setSelectedItemId(null);
      setCurrentPage("login");
      return;
    }

    if (GUEST_ONLY_PAGES.has(currentPage) && isAuthenticated) {
      setSelectedItemId(null);
      setCurrentPage(isStaff ? "review" : "home");
    }
  }, [loadingAuth, isAuthenticated, isStaff, currentPage]);

  function renderPage() {
    if (PROTECTED_PAGES.has(currentPage)) {
      if (loadingAuth) {
        return (
          <main className="section">
            <div className="container">
              <div className="state-box" role="status" aria-live="polite">
                <p>Checking your session...</p>
              </div>
            </div>
          </main>
        );
      }

      if (!isAuthenticated) {
        return null;
      }

      if (currentPage === "review" && !isStaff) {
        return (
          <main className="section">
            <div className="container">
              <div className="state-box state-error" role="alert">
                <h2>Staff Access Required</h2>
                <p>
                  You are signed in as a student. Only staff members can access
                  the Staff Claim Review dashboard.
                </p>
                <div className="hero-actions">
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => handleNavigate("home")}
                  >
                    Back to Home
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => handleNavigate("browse")}
                  >
                    Browse Items
                  </button>
                </div>
              </div>
            </div>
          </main>
        );
      }
    }

    if (GUEST_ONLY_PAGES.has(currentPage) && !loadingAuth && isAuthenticated) {
      return null;
    }

    if (currentPage === "browse" && selectedItemId) {
      return (
        <ItemDetailsPage
          itemId={selectedItemId}
          onBack={() => setSelectedItemId(null)}
          onNavigate={handleNavigate}
        />
      );
    }

    if (currentPage === "browse") {
      return <BrowseItemsPage onSelectItem={setSelectedItemId} />;
    }

    if (currentPage === "report") {
      return <ReportItemPage onNavigate={handleNavigate} />;
    }

    if (currentPage === "my-claims") {
      return <MyClaimsPage onNavigate={handleNavigate} />;
    }

    if (currentPage === "review") {
      return <StaffReviewPage />;
    }

    if (currentPage === "login") {
      return (
        <LoginPage
          onLoginSuccess={handleLoginSuccess}
          onNavigate={handleNavigate}
        />
      );
    }

    if (currentPage === "register") {
      return <RegisterPage onNavigate={handleNavigate} />;
    }

    return <LandingPage onNavigate={handleNavigate} />;
  }

  return (
    <>
      <Navbar currentPage={currentPage} onNavigate={handleNavigate} />
      {renderPage()}
      <footer className="footer">
        <div className="container">
          AIU FindIt &mdash; University Cloud Computing Project
        </div>
      </footer>
    </>
  );
}
