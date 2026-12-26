import { Link, Route, Routes } from "react-router-dom";
import { AppLayout, RequireRole } from "./components/AppLayout";
import { buttonClass, EmptyState } from "./components/ui";
import { useUser } from "./lib/auth";
import { deskRoles } from "./navigation";
import { AdminUsersPage, AuditPage } from "./pages/AdminPages";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { LandingPage } from "./pages/LandingPage";
import { MessagePage } from "./pages/MessagePage";
import { MessagesPage } from "./pages/MessagesPage";
import { ModelPage } from "./pages/ModelPage";
import { NetworkPage } from "./pages/NetworkPage";
import { NewMessagePage } from "./pages/NewMessagePage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { SettingsPage } from "./pages/SettingsPage";

/** The rescue center starts with the map, citizens with their messages. */
function HomePage() {
  return deskRoles.includes(useUser().role) ? (
    <NetworkPage />
  ) : (
    <MessagesPage />
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/app" element={<AppLayout />}>
        <Route index element={<HomePage />} />
        <Route path="network" element={<NetworkPage />} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="messages/:id" element={<MessagePage />} />
        <Route path="new" element={<NewMessagePage />} />
        <Route path="model" element={<ModelPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route element={<RequireRole roles={["admin"]} />}>
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="audit" element={<AuditPage />} />
        </Route>
      </Route>
      <Route
        path="*"
        element={
          <EmptyState
            title="Page not found"
            action={
              <Link to="/" className={buttonClass()}>
                Go to the start page
              </Link>
            }
          >
            The address may be wrong or the page was moved.
          </EmptyState>
        }
      />
    </Routes>
  );
}
