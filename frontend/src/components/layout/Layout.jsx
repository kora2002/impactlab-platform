import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";

export default function Layout() {
  return (
    <div style={{ display: "flex", minHeight: "100vh" }}>
      <Sidebar />
      <main
        style={{
          marginLeft: "230px",
          flex: 1,
          minWidth: 0, // sans cela un tableau large élargit toute la page, que « overflow-x: hidden » du body rogne
          padding: "1.5rem",
          background: "#f8f9fa",
          minHeight: "100vh",
        }}
      >
        <Outlet />
      </main>
    </div>
  );
}