import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import TrackingPage from "./TrackingPage.jsx";
import { usePath } from "./router.jsx";
import "./styles.css";

function Root() {
  const path = usePath();
  const match = path.match(/^\/track(?:\/([^/]+))?\/?$/);
  if (match) return <TrackingPage trackingNumber={match[1] ? decodeURIComponent(match[1]) : ""} />;
  return <App />;
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode><Root /></React.StrictMode>
);
