import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Circle,
  ClipboardList,
  ExternalLink,
  FileText,
  Globe2,
  GraduationCap,
  Handshake,
  Landmark,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Save,
  ScrollText,
  Settings,
  ShieldCheck,
  Table,
  X,
} from "lucide-react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";
import { authService, removeToken } from "@/services/api";
import { useNotifications } from "@/hooks/useNotifications";
import type { NotificationItem } from "@/types";

const cn = (...classes: string[]) => twMerge(clsx(classes));

type NavItem = {
  name: string;
  href: string;
  icon: typeof LayoutDashboard;
  external?: boolean;
};

type NavGroup = {
  label: string;
  items: NavItem[];
};

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Workflow",
    items: [
      { name: "Dashboard", href: "/", icon: LayoutDashboard },
      { name: "Email Inbox", href: "/inbox", icon: Mail },
      { name: "Review Queue", href: "/review", icon: ClipboardList },
      { name: "Verification", href: "/verification", icon: ShieldCheck },
    ],
  },
  {
    label: "Records",
    items: [
      { name: "Students", href: "/students", icon: GraduationCap },
      { name: "Placement Register", href: "/register", icon: Table },
      { name: "Offers & Policy", href: "/offers", icon: Handshake },
      { name: "Drives", href: "/drives", icon: CalendarDays },
    ],
  },
  {
    label: "Insights",
    items: [
      { name: "Analytics", href: "/analytics", icon: BarChart3 },
      { name: "Institution Report", href: "/institution", icon: Landmark },
      { name: "Public Stats", href: "/stats", icon: Globe2, external: true },
    ],
  },
  {
    label: "System",
    items: [
      { name: "Reports", href: "/reports", icon: FileText },
      { name: "Audit Log", href: "/audit", icon: ScrollText },
      { name: "Backup", href: "/backup", icon: Save },
      { name: "Settings", href: "/settings", icon: Settings },
    ],
  },
];

const NAV_ITEMS = NAV_GROUPS.flatMap((group) => group.items);

function matchesPath(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function readStoredUser(): { username: string; role?: string } | null {
  try {
    const raw = localStorage.getItem("placementsync_user");
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed.username === "string") {
      return { username: parsed.username, role: parsed.role };
    }
    return null;
  } catch {
    return null;
  }
}

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const location = useLocation();

  return (
    <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4" aria-label="Main navigation">
      {NAV_GROUPS.map((group) => (
        <div key={group.label}>
          <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-gray-400">
            {group.label}
          </p>
          <div className="space-y-1">
            {group.items.map((item) => {
              const Icon = item.icon;
              const active = matchesPath(location.pathname, item.href);
              const classes = cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-gray-600 hover:bg-gray-100 hover:text-gray-900",
              );

              if (item.external) {
                return (
                  <a
                    key={item.name}
                    href={item.href}
                    target="_blank"
                    rel="noreferrer"
                    onClick={onNavigate}
                    className={classes}
                  >
                    <Icon className="h-5 w-5 shrink-0" />
                    <span className="flex-1">{item.name}</span>
                    <ExternalLink className="h-3 w-3 text-gray-400" aria-hidden="true" />
                  </a>
                );
              }

              return (
                <Link
                  key={item.name}
                  to={item.href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  className={classes}
                >
                  <Icon className="h-5 w-5 shrink-0" />
                  {item.name}
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

export function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const token = localStorage.getItem("placementsync_token");
  const [user, setUser] = useState<{ username: string; role?: string } | null>(readStoredUser);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notificationCategory, setNotificationCategory] = useState("");
  const [notificationsUnreadOnly, setNotificationsUnreadOnly] = useState(false);
  const [showAllNotifications, setShowAllNotifications] = useState(false);
  const notificationsRef = useRef<HTMLDivElement | null>(null);
  const {
    notifications,
    unreadCount,
    connected,
    setFilter,
    refresh,
    markOneAsRead,
    markOneAsUnread,
    markAllAsRead,
    clearRead,
  } = useNotifications();

  // Keep the durable inbox filter in sync with the bell's filter chips.
  useEffect(() => {
    setFilter({
      unreadOnly: notificationsUnreadOnly || undefined,
      category: notificationCategory || undefined,
    });
    setShowAllNotifications(false);
  }, [notificationsUnreadOnly, notificationCategory, setFilter]);

  // The login response only carries a token, so fetch the profile once and
  // cache just the display fields alongside the token.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    authService
      .me()
      .then((response) => {
        if (cancelled) return;
        const next = { username: response.data.username, role: response.data.role };
        setUser(next);
        localStorage.setItem("placementsync_user", JSON.stringify(next));
      })
      .catch(() => {
        // A 401 is handled by the API interceptor; keep the cached fallback.
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  // Navigating closes any open overlays.
  useEffect(() => {
    setMobileOpen(false);
    setNotificationsOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileOpen(false);
    };
    document.addEventListener("keydown", onKey);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [mobileOpen]);

  useEffect(() => {
    if (!notificationsOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (
        notificationsRef.current &&
        !notificationsRef.current.contains(event.target as Node)
      ) {
        setNotificationsOpen(false);
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setNotificationsOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [notificationsOpen]);

  const handleLogout = () => {
    removeToken();
    localStorage.removeItem("placementsync_user");
    navigate("/login");
  };

  const openNotification = (notification: NotificationItem) => {
    if (!notification.is_read) {
      void markOneAsRead(notification.id);
    }
    setNotificationsOpen(false);
    if (notification.link) {
      navigate(notification.link);
    }
  };

  const notificationFilters = [
    {
      key: "all",
      label: "All",
      active: !notificationsUnreadOnly && !notificationCategory,
      apply: () => {
        setNotificationsUnreadOnly(false);
        setNotificationCategory("");
      },
    },
    {
      key: "unread",
      label: "Unread",
      active: notificationsUnreadOnly && !notificationCategory,
      apply: () => {
        setNotificationsUnreadOnly(true);
        setNotificationCategory("");
      },
    },
    {
      key: "verification",
      label: "Verification",
      active: notificationCategory === "verification",
      apply: () => {
        setNotificationsUnreadOnly(false);
        setNotificationCategory((current) =>
          current === "verification" ? "" : "verification",
        );
      },
    },
    {
      key: "offer",
      label: "Offers",
      active: notificationCategory === "offer",
      apply: () => {
        setNotificationsUnreadOnly(false);
        setNotificationCategory((current) => (current === "offer" ? "" : "offer"));
      },
    },
    {
      key: "drive",
      label: "Drives",
      active: notificationCategory === "drive",
      apply: () => {
        setNotificationsUnreadOnly(false);
        setNotificationCategory((current) => (current === "drive" ? "" : "drive"));
      },
    },
  ];

  const hasReadNotifications = notifications.some((item) => item.is_read);
  const visibleNotifications = showAllNotifications
    ? notifications
    : notifications.slice(0, 20);

  const displayName = user?.username ?? "User";
  const roleLabel = user?.role ? user.role.replace(/_/g, " ") : "staff";
  const initials = displayName.slice(0, 2).toUpperCase();
  const currentTitle =
    NAV_ITEMS.find((item) => !item.external && matchesPath(location.pathname, item.href))?.name ??
    "Dashboard";

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-gray-200 bg-white px-4 sm:px-6">
        {token && (
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-md p-2 text-gray-600 hover:bg-gray-100 md:hidden"
            aria-label="Open navigation"
            aria-expanded={mobileOpen}
          >
            <Menu className="h-5 w-5" />
          </button>
        )}

        <Link to="/" className="flex items-center gap-2" aria-label="PlacementSync dashboard">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-indigo-600 text-sm font-bold text-white">
            PS
          </span>
          <span className="font-bold tracking-tight text-gray-900">PlacementSync</span>
        </Link>

        {token && (
          <div className="ml-4 hidden items-center gap-1.5 text-sm lg:flex">
            <ChevronRight className="h-4 w-4 text-gray-300" aria-hidden="true" />
            <span className="font-medium text-gray-600">{currentTitle}</span>
          </div>
        )}

        <div className="ml-auto flex items-center gap-1.5 sm:gap-3">
          {token ? (
            <>
              <div className="relative" ref={notificationsRef}>
                <button
                  type="button"
                  onClick={() => {
                    setNotificationsOpen((open) => !open);
                    if (!notificationsOpen) void refresh();
                  }}
                  className="relative rounded-full p-2 text-gray-600 hover:bg-gray-100 hover:text-indigo-600"
                  aria-label={
                    unreadCount > 0
                      ? `Notifications, ${unreadCount} unread`
                      : "Notifications"
                  }
                  aria-expanded={notificationsOpen}
                  aria-haspopup="true"
                >
                  <Bell className="h-5 w-5" />
                  {unreadCount > 0 && (
                    <span className="absolute right-0 top-0 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                      {unreadCount > 9 ? "9+" : unreadCount}
                    </span>
                  )}
                </button>

                {notificationsOpen && (
                  <div className="absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-gray-200 bg-white shadow-xl">
                    <div className="border-b border-gray-100 px-4 py-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="text-sm font-semibold text-gray-900">Notifications</h3>
                          <p className="flex items-center gap-1.5 text-xs text-gray-500">
                            <span
                              className={`inline-block h-1.5 w-1.5 rounded-full ${
                                connected ? "bg-emerald-500" : "bg-gray-300"
                              }`}
                            />
                            {unreadCount} unread · {connected ? "live" : "reconnecting"}
                          </p>
                        </div>
                        <div className="flex flex-col items-end gap-1">
                          <button
                            type="button"
                            onClick={() => void markAllAsRead()}
                            disabled={unreadCount === 0}
                            className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 disabled:cursor-not-allowed disabled:text-gray-300"
                          >
                            Mark all read
                          </button>
                          <button
                            type="button"
                            onClick={() => void clearRead()}
                            disabled={!hasReadNotifications}
                            className="text-[11px] font-medium text-gray-500 hover:text-gray-700 disabled:cursor-not-allowed disabled:text-gray-300"
                          >
                            Clear read
                          </button>
                        </div>
                      </div>
                      <div
                        className="mt-2 flex flex-wrap gap-1"
                        role="group"
                        aria-label="Filter notifications"
                      >
                        {notificationFilters.map((chip) => (
                          <button
                            key={chip.key}
                            type="button"
                            onClick={chip.apply}
                            aria-pressed={chip.active}
                            className={`rounded-full px-2 py-0.5 text-[11px] font-medium transition-colors ${
                              chip.active
                                ? "bg-indigo-100 text-indigo-700"
                                : "bg-gray-50 text-gray-500 hover:bg-gray-100"
                            }`}
                          >
                            {chip.label}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="max-h-96 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <div className="px-4 py-8 text-center">
                          <Bell className="mx-auto h-6 w-6 text-gray-300" />
                          <p className="mt-2 text-sm font-medium text-gray-600">
                            {notificationsUnreadOnly
                              ? "No unread notifications"
                              : notificationCategory
                                ? "Nothing in this category yet"
                                : "No notifications yet"}
                          </p>
                          <p className="mt-0.5 text-xs text-gray-400">
                            {notificationsUnreadOnly
                              ? "You're all caught up."
                              : "Verification updates, offer responses and deadline reminders are kept here."}
                          </p>
                        </div>
                      ) : (
                        <>
                          {visibleNotifications.map((notification) => {
                            const urgent =
                              notification.severity === "warning" ||
                              notification.severity === "critical";
                            return (
                              <div
                                key={notification.id}
                                className={`flex items-start gap-1 border-b border-gray-50 pr-2 last:border-b-0 ${
                                  notification.is_read ? "" : "bg-indigo-50/40"
                                }`}
                              >
                                <button
                                  type="button"
                                  onClick={() => openNotification(notification)}
                                  className="flex min-w-0 flex-1 items-start gap-2.5 px-4 py-3 text-left hover:bg-gray-50/80"
                                >
                                  <span
                                    className={`mt-1.5 inline-block h-2 w-2 shrink-0 rounded-full ${
                                      notification.is_read
                                        ? "bg-transparent"
                                        : urgent
                                          ? "bg-amber-500"
                                          : "bg-indigo-500"
                                    }`}
                                    aria-hidden="true"
                                  />
                                  <span className="min-w-0 flex-1">
                                    <span
                                      className={`block truncate text-sm ${
                                        notification.is_read
                                          ? "font-medium text-gray-700"
                                          : "font-semibold text-gray-900"
                                      }`}
                                    >
                                      {notification.title}
                                    </span>
                                    <span className="mt-0.5 block text-xs leading-snug text-gray-600">
                                      {notification.message}
                                    </span>
                                    <span className="mt-1 block text-[11px] text-gray-400">
                                      {new Date(notification.created_at).toLocaleString()}
                                    </span>
                                  </span>
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    notification.is_read
                                      ? void markOneAsUnread(notification.id)
                                      : void markOneAsRead(notification.id)
                                  }
                                  className="mt-2 shrink-0 rounded-md p-1.5 text-gray-400 hover:bg-gray-100 hover:text-indigo-600"
                                  aria-label={
                                    notification.is_read
                                      ? "Mark as unread"
                                      : "Mark as read"
                                  }
                                  title={
                                    notification.is_read
                                      ? "Mark as unread"
                                      : "Mark as read"
                                  }
                                >
                                  {notification.is_read ? (
                                    <Circle className="h-3.5 w-3.5" />
                                  ) : (
                                    <CheckCircle2 className="h-3.5 w-3.5" />
                                  )}
                                </button>
                              </div>
                            );
                          })}
                          {!showAllNotifications && notifications.length > 20 && (
                            <button
                              type="button"
                              onClick={() => setShowAllNotifications(true)}
                              className="w-full border-t border-gray-100 px-4 py-2 text-xs font-semibold text-indigo-600 hover:bg-gray-50"
                            >
                              Show all {notifications.length}
                            </button>
                          )}
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>

              <div
                className="hidden items-center gap-2 rounded-full border border-gray-200 bg-gray-50 py-1 pl-1 pr-3 sm:flex"
                title={`${displayName} · ${roleLabel}`}
              >
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-600 text-[11px] font-bold text-white">
                  {initials}
                </span>
                <span className="leading-tight">
                  <span className="block max-w-[10rem] truncate text-xs font-semibold text-gray-800">
                    {displayName}
                  </span>
                  <span className="block text-[10px] uppercase tracking-wide text-gray-500">
                    {roleLabel}
                  </span>
                </span>
              </div>

              <div
                className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white sm:hidden"
                title={`${displayName} · ${roleLabel}`}
              >
                {initials}
              </div>

              <button
                type="button"
                onClick={handleLogout}
                className="btn-outline px-2.5 py-1.5 text-sm"
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4 sm:mr-2" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => navigate("/login")}
              className="btn-primary px-4 py-2 text-sm"
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      <div className="flex">
        <aside className="sticky top-16 hidden h-[calc(100vh-4rem)] w-64 shrink-0 flex-col border-r border-gray-200 bg-white md:flex">
          <SidebarNav />
          <div className="border-t border-gray-200 px-4 py-3 text-[11px] leading-relaxed text-gray-400">
            Every register entry requires human approval.
          </div>
        </aside>

        <div className="min-w-0 flex-1">{children}</div>
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden" role="presentation">
          <div
            className="absolute inset-0 bg-gray-900/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div
            className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white shadow-2xl"
            role="dialog"
            aria-modal="true"
            aria-label="Navigation"
          >
            <div className="flex h-16 items-center justify-between border-b border-gray-200 px-4">
              <span className="flex items-center gap-2 font-bold tracking-tight text-gray-900">
                <span className="flex h-8 w-8 items-center justify-center rounded-md bg-indigo-600 text-sm font-bold text-white">
                  PS
                </span>
                PlacementSync
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-2 text-gray-500 hover:bg-gray-100"
                aria-label="Close navigation"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarNav onNavigate={() => setMobileOpen(false)} />
            <div className="border-t border-gray-200 px-4 py-3 text-xs text-gray-500">
              Signed in as <span className="font-semibold text-gray-700">{displayName}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
