import {
  Bell,
  Brain,
  MessageSquareText,
  PenLine,
  RadioTower,
  ScrollText,
  Settings,
  Users,
  type LucideIcon,
} from "lucide-react";

export const roles = ["citizen", "coordinator", "admin"];
export const deskRoles = ["coordinator", "admin"];

type NavigationItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  roles?: string[];
};

export const navigation: NavigationItem[] = [
  {
    to: "/app",
    label: "My messages",
    icon: MessageSquareText,
    roles: ["citizen"],
  },
  { to: "/app", label: "Network", icon: RadioTower, roles: deskRoles },
  {
    to: "/app/messages",
    label: "Messages",
    icon: MessageSquareText,
    roles: deskRoles,
  },
  { to: "/app/new", label: "Write a message", icon: PenLine },
  {
    to: "/app/network",
    label: "Network",
    icon: RadioTower,
    roles: ["citizen"],
  },
  { to: "/app/model", label: "How good is it?", icon: Brain },
  { to: "/app/users", label: "Users", icon: Users, roles: ["admin"] },
  { to: "/app/audit", label: "Audit log", icon: ScrollText, roles: ["admin"] },
  { to: "/app/notifications", label: "Notifications", icon: Bell },
  { to: "/app/settings", label: "Settings", icon: Settings },
];
