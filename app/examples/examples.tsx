import * as React from "react";

export interface examplesProps {}

// 1. Define types for State and Actions
interface CounterState {
  count: number;
  step: number;
}

type CounterAction =
  | { type: "increment" }
  | { type: "decrement" }
  | { type: "set_step"; payload: number }
  | { type: "reset" };

// 2. Define the initial state
const initialState: CounterState = {
  count: 0,
  step: 1,
};

function examples({}: examplesProps) {
  return <>examples</>;
}

export default examples;
