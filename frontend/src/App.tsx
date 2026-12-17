import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { Dashboard } from "@/pages/Dashboard";
import { Inbox } from "@/pages/Inbox";
import { Review } from "@/pages/Review";
import { Register } from "@/pages/Register";
import { Settings } from "@/pages/Settings";
import { Audit } from "@/pages/Audit";
import { Backup as BackupPage } from "@/pages/Backup";
import { Login } from "@/pages/Login";
import { Reports } from "@/pages/Reports";
import { Verification } from "@/pages/Verification";
import { Drives } from "@/pages/Drives";
import { Offers } from "@/pages/Offers";
import { Analytics } from "@/pages/Analytics";
import { Students } from "@/pages/Students";
import { InstitutionReport } from "@/pages/InstitutionReport";
import { PublicStats } from "@/pages/PublicStats";
import { StudentLogin } from "@/pages/StudentLogin";
import { StudentPortal } from "@/pages/StudentPortal";
import { getStudentToken, getToken } from "@/services/api";

// Wrapper that requires a staff session.
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const token = getToken();
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

// Wrapper that requires a student session. Students have their own token so a
// student can never land in the staff console (and vice versa).
function StudentRoute({ children }: { children: React.ReactNode }) {
  const token = getStudentToken();
  if (!token) {
    return <Navigate to="/student/login" replace />;
  }
  return <>{children}</>;
}

function StaffPage({ children }: { children: React.ReactNode }) {
  return (
    <ProtectedRoute>
      <Layout>{children}</Layout>
    </ProtectedRoute>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/stats" element={<PublicStats />} />
        <Route path="/student/login" element={<StudentLogin />} />
        <Route
          path="/student"
          element={
            <StudentRoute>
              <StudentPortal />
            </StudentRoute>
          }
        />

        <Route path="/" element={<StaffPage><Dashboard /></StaffPage>} />
        <Route path="/inbox" element={<StaffPage><Inbox /></StaffPage>} />
        <Route path="/review" element={<StaffPage><Review /></StaffPage>} />
        <Route path="/students" element={<StaffPage><Students /></StaffPage>} />
        <Route path="/register" element={<StaffPage><Register /></StaffPage>} />
        <Route path="/verification" element={<StaffPage><Verification /></StaffPage>} />
        <Route path="/drives" element={<StaffPage><Drives /></StaffPage>} />
        <Route path="/offers" element={<StaffPage><Offers /></StaffPage>} />
        <Route path="/analytics" element={<StaffPage><Analytics /></StaffPage>} />
        <Route path="/institution" element={<StaffPage><InstitutionReport /></StaffPage>} />
        <Route path="/reports" element={<StaffPage><Reports /></StaffPage>} />
        <Route path="/audit" element={<StaffPage><Audit /></StaffPage>} />
        <Route path="/backup" element={<StaffPage><BackupPage /></StaffPage>} />
        <Route path="/settings" element={<StaffPage><Settings /></StaffPage>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
