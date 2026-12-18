import Container from "@mui/material/Container";
import MrAgentUI from "./components/MrAgentUI";
import "./globals.css";

export default function Home() {
  return (
    <Container
      sx={{
        height: "100vh",
        width: "100vw",
        overflowX: "hidden",
        overflowY: "auto",
        p: 0,
        m: 0,
      }}>
      <MrAgentUI />
    </Container>
  );
}
