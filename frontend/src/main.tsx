import "@fontsource-variable/inter";
import "./index.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CircleHelp, Layers3, type LucideIcon } from "lucide-react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router";
import { AppShell, navigation } from "@/components/app-shell";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dashboard } from "@/features/dashboard/dashboard";

function ModulePage({
  title,
  icon: Icon = Layers3,
  missing = false,
}: {
  title: string;
  icon?: LucideIcon;
  missing?: boolean;
}) {
  return (
    <>
      <div className="page-heading"><h1>{title}</h1></div>
      <Card aria-label={title} className="module-card">
        <div className="state-message">
          <span className="state-icon"><Icon aria-hidden="true" size={26} strokeWidth={1.6} /></span>
          <h2>{missing ? "Không tìm thấy trang này" : "Tính năng chưa khả dụng"}</h2>
          {missing && <p>Kiểm tra lại địa chỉ hoặc trở về Tổng quan.</p>}
        </div>
        <Link to="/dashboard" className={buttonVariants({ variant: "outline" })}>Về Tổng quan</Link>
      </Card>
    </>
  );
}

const queryClient = new QueryClient();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<Navigate replace to="/dashboard" />} />
            <Route path="/dashboard" element={<Dashboard />} />
            {navigation.slice(1).map(({ path, label, icon }) => (
              <Route key={path} path={path} element={<ModulePage title={label} icon={icon} />} />
            ))}
            <Route path="/login" element={<ModulePage title="Đăng nhập" />} />
            <Route path="*" element={<ModulePage title="Trang không tồn tại" icon={CircleHelp} missing />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
