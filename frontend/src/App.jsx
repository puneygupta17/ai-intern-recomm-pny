/** Route table (design §8.1). Each role's pages sit behind ProtectedRoute. */
import { Navigate, Route, Routes, useLocation } from 'react-router'

import Layout from './components/Layout.jsx'
import { homeFor, useAuth } from './hooks/useAuth.js'
import AdminPanel from './pages/admin/AdminPanel.jsx'
import Landing from './pages/Landing.jsx'
import About from './pages/public/About.jsx'
import ForRecruiters from './pages/public/ForRecruiters.jsx'
import ForStudents from './pages/public/ForStudents.jsx'
import HowItWorks from './pages/public/HowItWorks.jsx'
import Privacy from './pages/public/Privacy.jsx'
import ForgotPassword from './pages/ForgotPassword.jsx'
import Login from './pages/Login.jsx'
import NotFound from './pages/NotFound.jsx'
import Applicants from './pages/recruiter/Applicants.jsx'
import CompanyProfile from './pages/recruiter/CompanyProfile.jsx'
import PostingForm from './pages/recruiter/PostingForm.jsx'
import RecruiterDashboard from './pages/recruiter/RecruiterDashboard.jsx'
import Register from './pages/Register.jsx'
import ResetPassword from './pages/ResetPassword.jsx'
import Applications from './pages/student/Applications.jsx'
import InternshipDetail from './pages/student/InternshipDetail.jsx'
import Profile from './pages/student/Profile.jsx'
import Recommendations from './pages/student/Recommendations.jsx'
import Saved from './pages/student/Saved.jsx'
import Search from './pages/student/Search.jsx'
import StudentDashboard from './pages/student/StudentDashboard.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'

function PublicOnly({ children }) {
  const { user } = useAuth()
  const location = useLocation()
  // After a login, go back to the page ProtectedRoute sent the visitor from; it checks the role again.
  return user ? <Navigate to={location.state?.from || homeFor(user.role)} replace /> : children
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<PublicOnly><Landing /></PublicOnly>} />
        <Route path="how-it-works" element={<HowItWorks />} />
        <Route path="students" element={<ForStudents />} />
        <Route path="recruiters" element={<ForRecruiters />} />
        <Route path="about" element={<About />} />
        <Route path="privacy" element={<Privacy />} />
        <Route path="login" element={<PublicOnly><Login /></PublicOnly>} />
        <Route path="forgot-password" element={<PublicOnly><ForgotPassword /></PublicOnly>} />
        <Route path="reset-password" element={<ResetPassword />} />
        <Route path="register" element={<PublicOnly><Register /></PublicOnly>} />

        <Route element={<ProtectedRoute roles={['student']} />}>
          <Route path="student" element={<StudentDashboard />} />
          <Route path="student/profile" element={<Profile />} />
          <Route path="student/recommendations" element={<Recommendations />} />
          <Route path="student/internships" element={<Search />} />
          <Route path="student/internships/:id" element={<InternshipDetail />} />
          <Route path="student/saved" element={<Saved />} />
          <Route path="student/applications" element={<Applications />} />
        </Route>

        <Route element={<ProtectedRoute roles={['recruiter']} />}>
          <Route path="recruiter" element={<RecruiterDashboard />} />
          <Route path="recruiter/internships/new" element={<PostingForm />} />
          <Route path="recruiter/internships/:id/edit" element={<PostingForm />} />
          <Route path="recruiter/internships/:id/applicants" element={<Applicants />} />
          <Route path="recruiter/profile" element={<CompanyProfile />} />
        </Route>

        <Route element={<ProtectedRoute roles={['admin']} />}>
          <Route path="admin" element={<AdminPanel />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
