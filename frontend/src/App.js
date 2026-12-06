import { useEffect } from "react";

// PawCare AI is a Flask + Jinja2 app. In the Emergent preview it is served
// under /api, so this placeholder simply forwards visitors there.
export default function App() {
  useEffect(() => {
    window.location.replace("/api/");
  }, []);
  return <p style={{ fontFamily: "sans-serif", padding: 24 }}>Opening PawCare AI…</p>;
}
