import { Platform } from "react-native";
import Constants from "expo-constants";

/**
 * API base URL. Set EXPO_PUBLIC_API_URL or app.json extra.apiUrl.
 * Android emulator: 10.0.2.2 → host machine. Physical device: use your PC LAN IP.
 */
export function getApiBase() {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return String(fromEnv).replace(/\/$/, "");
  const extra = Constants.expoConfig?.extra ?? {};
  if (extra.apiUrl) return String(extra.apiUrl).replace(/\/$/, "");
  if (__DEV__ && Platform.OS === "android") return "http://10.0.2.2:5000";
  return "http://127.0.0.1:5000";
}
