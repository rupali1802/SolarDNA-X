import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { ToastProvider } from './components/Toast'
import ProtectedRoute from './components/ProtectedRoute'
import DashboardLayout from './layouts/DashboardLayout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Panels from './pages/Panels'
import PanelRegister from './pages/PanelRegister'
import PanelDetails from './pages/PanelDetails'
import EnergyDNA from './pages/EnergyDNA'
import Maintenance from './pages/Maintenance'
import Alerts from './pages/Alerts'
import AdminUsers from './pages/AdminUsers'
import NotFound from './pages/NotFound'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/login" element={<Login />} />

            <Route element={<ProtectedRoute />}>
              <Route element={<DashboardLayout />}>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/panels" element={<Panels />} />
                <Route path="/panels/register" element={<PanelRegister />} />
                <Route path="/panels/:energyDnaId" element={<PanelDetails />} />
                <Route path="/energy-dna" element={<EnergyDNA />} />
                <Route path="/energy-dna/:energyDnaId" element={<PanelDetails />} />
                <Route path="/maintenance" element={<Maintenance />} />
                <Route path="/alerts" element={<Alerts />} />
                <Route path="/admin/users" element={<AdminUsers />} />
              </Route>
            </Route>

            <Route path="*" element={<NotFound />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
