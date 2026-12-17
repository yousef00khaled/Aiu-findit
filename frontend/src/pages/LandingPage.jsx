export default function LandingPage({ onNavigate }) {
  return (
    <main>
      <section id="home" className="hero">
        <div className="container">
          <span className="hero-pill">Campus Lost &amp; Found Platform</span>
          <h1>
            Lost something on campus? <span>AIU FindIt</span> helps bring it back.
          </h1>
          <p>
            A central place for AIU students and staff to report lost or found
            belongings, search campus listings, and coordinate safe returns.
          </p>
          <div className="hero-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate("browse")}
            >
              Browse Lost &amp; Found
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate("report")}
            >
              Report an Item
            </button>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="section">
        <div className="container">
          <h2 className="section-title">How It Works</h2>
          <p className="section-subtitle">
            Three simple steps to reconnect lost belongings with their owners.
          </p>

          <div className="grid">
            <article className="card">
              <div className="card-step">1</div>
              <h3>Report Lost or Found</h3>
              <p>
                Post details about an item you lost or found on campus, including
                location, date, and an optional photo.
              </p>
            </article>

            <article className="card">
              <div className="card-step">2</div>
              <h3>Search Listings</h3>
              <p>
                Filter active campus reports by item type and status to quickly
                spot potential matches.
              </p>
            </article>

            <article className="card">
              <div className="card-step">3</div>
              <h3>Claim &amp; Return</h3>
              <p>
                Submit a claim to verify ownership and mark items as returned once
                they are safely handed back.
              </p>
            </article>
          </div>
        </div>
      </section>
    </main>
  );
}
