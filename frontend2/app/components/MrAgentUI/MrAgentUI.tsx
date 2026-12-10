"use client";
import React from "react";
import AddCommentIcon from "@mui/icons-material/AddComment";
import SendIcon from "@mui/icons-material/Send";
import AppBar from "@mui/material/AppBar";
// import { styled } from "@mui/material/styles";
// import Paper from "@mui/material/Paper";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Container from "@mui/material/Container";
import Grid from "@mui/material/Grid";
import CssBaseline from "@mui/material/CssBaseline";
import FormControlLabel from "@mui/material/FormControlLabel";
import IconButton from "@mui/material/IconButton";
import Stack from "@mui/material/Stack";
import Switch from "@mui/material/Switch";
import TextField from "@mui/material/TextField";
import Toolbar from "@mui/material/Toolbar";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import { useCallback, useEffect, useRef, useState } from "react";
import { getHealth, streamChat } from "./api";
import ChatMessageView, { type ChatMessage } from "./components/ChatMessage";
import type { Health } from "./types";
import "./global.css";

export interface MrAgentUIProps {
  data?: Array<Record<string, unknown>>;
}

const theme = createTheme({
  palette: { mode: "dark", primary: { main: "#212129" } },
  // palette: { mode: "dark", primary: { main: "#131b30" } },
});

const EXAMPLES = [
  "Write a slugify function with unit tests",
  "Design a sign-in screen",
  "How should I structure a multi-tenant FastAPI service?",
];

let counter = 0;
const nextId = () => `m${++counter}`;

export default function MrAgentUI({ data = [] }: MrAgentUIProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [threadId, setThreadId] = useState<string | undefined>();
  const [verify, setVerify] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [appdata, setAppData] = useState<Array<Record<string, unknown>>>(data);
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  if (appdata.length === 0 || !data) {
    setAppData([]);
  }

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then(setHealth)
      .catch((error: unknown) => {
        if ((error as Error).name !== "AbortError") setHealthError(true);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages]);

  const patchAssistant = useCallback(
    (id: string, patch: (m: ChatMessage) => ChatMessage) => {
      setMessages((current) =>
        current.map((m) => (m.id === id ? patch(m) : m)),
      );
    },
    [],
  );

  const send = useCallback(
    async (text: string) => {
      const message = text.trim();
      if (!message || busy) return;
      const assistantId = nextId();
      setMessages((current) => [
        ...current,
        { id: nextId(), role: "user", content: message },
        {
          id: assistantId,
          role: "assistant",
          content: "",
          request: message,
          steps: [],
          pending: true,
        },
      ]);
      setInput("");
      setBusy(true);
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await streamChat(
          { message, thread_id: threadId, verify },
          {
            onStart: setThreadId,
            onStep: (step) =>
              patchAssistant(assistantId, (m) => ({
                ...m,
                steps: [...(m.steps ?? []), step],
              })),
            onFinal: (result) =>
              patchAssistant(assistantId, (m) => ({
                ...m,
                content: result.reply,
                result,
                pending: false,
              })),
            onError: (error) =>
              patchAssistant(assistantId, (m) => ({
                ...m,
                error,
                pending: false,
              })),
          },
          controller.signal,
        );
      } catch (error) {
        if ((error as Error).name !== "AbortError") {
          patchAssistant(assistantId, (m) => ({
            ...m,
            error:
              "Could not reach the Mr.Agent API. Is the backend running on port 8000?",
          }));
        }
      } finally {
        patchAssistant(assistantId, (m) => ({ ...m, pending: false }));
        setBusy(false);
      }
    },
    [busy, patchAssistant, threadId, verify],
  );

  const newChat = () => {
    abortRef.current?.abort();
    setMessages([]);
    setThreadId(undefined);
    setBusy(false);
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box
        style={{ backgroundColor: "rgb(0, 0, 0 / 74%)" }}
        sx={{
          height: "100vh",
          display: "flex",
          flexDirection: "column",
          backgroundColor: "#212129",
        }}>
        <AppBar
          position="static"
          color="default"
          sx={{ backgroundColor: "#212129" }}
          elevation={1}>
          <Toolbar sx={{ gap: 1.5 }}>
            <Typography variant="h6" sx={{ flexGrow: 1 }}>
              Mr.Agent
            </Typography>
            {healthError && (
              <Chip size="small" color="error" label="API offline" />
            )}
            {health?.demo_mode && (
              <Chip size="small" color="warning" label="Demo mode" />
            )}
            {health && !health.demo_mode && (
              <Chip
                size="small"
                color={health.llm_configured ? "success" : "warning"}
                label={
                  health.llm_configured
                    ? `${health.llm_local ? "Local · " : ""}${health.model.split("/").pop()}`
                    : "No API key"
                }
              />
            )}
            {health && (
              <Chip
                size="small"
                variant="outlined"
                color={health.docker_available ? "default" : "warning"}
                label={
                  health.docker_available
                    ? "Docker ready"
                    : "Docker unavailable"
                }
              />
            )}
            <Tooltip title="New chat">
              <IconButton aria-label="New chat" onClick={newChat}>
                <AddCommentIcon />
              </IconButton>
            </Tooltip>
          </Toolbar>
        </AppBar>

        <Container
          maxWidth="md"
          sx={{
            flex: 1,
            overflow: "auto",
            py: 3,
            backgroundColor: "background.default",
          }}
          classes={{
            root: "scrollbar-thin, scrollbar-thumb-slate-500, scrollbar-track-slate-100",
          }}>
          {messages.length === 0 ? (
            <Stack spacing={2} sx={{ mt: 8, alignItems: "center" }}>
              <Typography variant="h5">What should we build?</Typography>
              <Typography color="text.secondary" align="center">
                Ask for advice, a UI wireframe, or working code that is tested
                in a sandbox.
              </Typography>
              <Stack
                direction="row"
                useFlexGap
                spacing={1}
                sx={{ flexWrap: "wrap", justifyContent: "center" }}>
                {EXAMPLES.map((example) => (
                  <Chip
                    key={example}
                    label={example}
                    onClick={() => void send(example)}
                  />
                ))}
              </Stack>
            </Stack>
          ) : (
            <Stack spacing={2} aria-live="polite">
              {messages.map((m) => (
                <ChatMessageView key={m.id} message={m} />
              ))}
              <div ref={endRef} />
            </Stack>
          )}
        </Container>

        <Box
          component="form"
          sx={{
            borderTop: 1,
            borderColor: "divider",
            bgcolor: "background.paper",
            py: 2,
          }}
          onSubmit={(event) => {
            event.preventDefault();
            void send(input);
          }}>
          <Container maxWidth="md">
            <Box sx={{ flexGrow: 1 }}>
              <Grid container spacing={0}>
                <Grid size="grow">
                  <TextField
                    fullWidth
                    multiline
                    maxRows={6}
                    placeholder="Message Mr.Agent…  (Enter to send, Shift+Enter for a new line)"
                    value={input}
                    sx={{
                      // backgroundColor: "#050505",
                      // padding: "2rem 100px 2rem 2rem !important",
                      height: "100%",
                    }}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" && !event.shiftKey) {
                        event.preventDefault();
                        void send(input);
                      }
                    }}
                    slotProps={{
                      htmlInput: {
                        "aria-label": "Message",
                        maxLength: 8000,
                      },
                    }}
                  />
                </Grid>
                <Grid sx={{ width: "64px" }}>
                  <Button
                    type="submit"
                    aria-label="Send"
                    variant="contained"
                    disabled={busy || !input.trim()}
                    sx={{
                      backgroundColor: "transparent",
                      width: "100%",
                      height: "100%",
                      borderRadiusTopLeft: 0,
                      borderRadiusBottomLeft: 0,
                    }}>
                    <SendIcon />
                  </Button>
                </Grid>
              </Grid>
            </Box>

            <FormControlLabel
              sx={{ mt: 0.5 }}
              control={
                <Switch
                  size="small"
                  checked={verify}
                  onChange={(e) => setVerify(e.target.checked)}
                />
              }
              label="Run generated Python code in the sandbox and self-correct (off = just show the code)"
              slotProps={{ typography: { variant: "caption" } }}
            />
          </Container>
        </Box>
      </Box>
    </ThemeProvider>
  );
}
