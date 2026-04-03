import axios from "axios";
import { getApiBase } from "./config";

export function createClient(token) {
  const base = getApiBase();
  const c = axios.create({
    baseURL: base,
    headers: { "Content-Type": "application/json" },
    timeout: 120000,
  });
  if (token) {
    c.defaults.headers.common.Authorization = `Bearer ${token}`;
  }
  return c;
}
