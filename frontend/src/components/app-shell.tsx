import {
  BookOpen, CalendarDays, CircleAlert, GraduationCap, House, Menu,
  PanelLeftClose, PanelLeftOpen, Settings, Users, Wallet, X, Presentation,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { Button } from "@/components/ui/button";
import { useSystemStatus } from "@/lib/api";

export const navigation = [
  { path: "/dashboard", label: "Tổng quan", icon: House },
  { path: "/schedule", label: "Lịch học", icon: CalendarDays },
  { path: "/students", label: "Học sinh", icon: Users },
  { path: "/classes", label: "Lớp học", icon: BookOpen },
  { path: "/teaching", label: "Tiến độ giảng dạy", icon: Presentation },
  { path: "/tuition", label: "Học phí", icon: Wallet },
  { path: "/teachers", label: "Giáo viên", icon: GraduationCap },
  { path: "/settings", label: "Cài đặt", icon: Settings },
] as const;

function Brand({ onClick }: { onClick?: () => void }) {
  return (
    <Link to="/dashboard" aria-label="TCMS · Tổng quan" className="brand" onClick={onClick}>
      <span className="brand-icon"><GraduationCap aria-hidden="true" size={23} /></span>
      <span className="side-label">
        <strong>TCMS</strong>
        <span>Quản lý trung tâm</span>
      </span>
    </Link>
  );
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Điều hướng chính" className="navigation">
      {navigation.map(({ path, label, icon: Icon }) => (
        <NavLink key={path} to={path} title={label} aria-label={label} onClick={onNavigate}>
          <Icon aria-hidden="true" size={19} strokeWidth={1.75} />
          <span className="side-label">{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}

function ConnectionStatus() {
  const status = useSystemStatus();
  const text = status.isFetching
    ? "Đang kiểm tra"
    : status.isError
      ? "Chưa sẵn sàng"
      : status.isSuccess
        ? "Đã kết nối"
        : "Đang chờ";
  return (
    <span role="status" className="connection" data-state={status.isFetching ? "pending" : status.status}>
      {status.isError && !status.isFetching
        ? <CircleAlert aria-hidden="true" size={14} />
        : <span aria-hidden="true" className="connection-dot" />}
      {text}
    </span>
  );
}

export function AppShell() {
  const { pathname } = useLocation();
  const label = navigation.find(({ path }) => path === pathname)?.label
    ?? (pathname === "/login" ? "Đăng nhập" : "Trang không tồn tại");
  const [collapsed, setCollapsed] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);
  const closeDrawer = () => drawer.current?.close();

  useEffect(() => {
    document.title = `${label} · TCMS`;
  }, [label]);

  return (
    <div className="app-shell" data-collapsed={collapsed}>
      <a className="skip-link" href="#main-content">Đến nội dung chính</a>
      <aside className="desktop-sidebar" aria-label="Thanh bên">
        <Brand />
        <Navigation />
        <div className="sidebar-footer">
          <Button
            variant="ghost"
            className="collapse-nav"
            aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
            onClick={() => setCollapsed((value) => !value)}
          >
            {collapsed ? <PanelLeftOpen aria-hidden="true" /> : <PanelLeftClose aria-hidden="true" />}
            <span className="side-label">Thu gọn thanh bên</span>
          </Button>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <Button
            variant="ghost"
            size="icon"
            className="mobile-menu"
            aria-label="Mở điều hướng"
            aria-haspopup="dialog"
            onClick={() => drawer.current?.showModal()}
          >
            <Menu aria-hidden="true" />
          </Button>
          <div className="breadcrumb"><span>TCMS</span><span aria-hidden="true">/</span><strong>{label}</strong></div>
          <ConnectionStatus />
        </header>
        <main id="main-content" className="main-content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>

      <dialog
        ref={drawer}
        className="nav-drawer"
        aria-label="Menu TCMS"
        onClick={(event) => { if (event.target === event.currentTarget) closeDrawer(); }}
      >
        <div className="drawer-content">
          <div className="drawer-heading">
            <Brand onClick={closeDrawer} />
            <Button variant="ghost" size="icon" aria-label="Đóng điều hướng" onClick={closeDrawer}>
              <X aria-hidden="true" />
            </Button>
          </div>
          <Navigation onNavigate={closeDrawer} />
        </div>
      </dialog>
    </div>
  );
}
