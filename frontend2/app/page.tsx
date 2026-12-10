import * as React from "react";
import Container from "@mui/material/Container";
import MrAgentUI from "./components/MrAgentUI/MrAgentUI";

export default function Home() {
  return (
    <Container
      sx={{
        height: "100vh",
        width: "100vw",
        overflowX: "hidden",
        overflowY: "auto",
      }}
      classes={{
        root: "scrollbar-thin scrollbar-thumb-slate-500 scrollbar-track-slate-100",
      }}>
      <MrAgentUI />
    </Container>
  );
}
