import * as React from "react";
import { styled } from "@mui/material/styles";
import Paper from "@mui/material/Paper";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import CssBaseline from "@mui/material/CssBaseline";

interface ItemProps {
  children: React.ReactNode;
}

const theme = createTheme({
  palette: { mode: "dark", primary: { main: "#131b30" } },
});

const ItemPaper = styled(Paper)(({ theme }) => ({
  backgroundColor: "rgb(17, 23, 29)",
  ...theme.typography.body2,
  padding: theme.spacing(1),
  textAlign: "center",
  color: (theme.vars ?? theme).palette.text.secondary,
  ...theme.applyStyles("dark", {
    backgroundColor: "#1A2027",
  }),
}));

const Item: React.FC<ItemProps> = ({ children }) => {
  return (
    <>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <ItemPaper>{children}</ItemPaper>
      </ThemeProvider>
    </>
  );
};

export default Item;
