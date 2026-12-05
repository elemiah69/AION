import { useColorScheme } from "react-native";
import { palette } from "@aion/ui-tokens";

export function useTheme() {
  return palette[useColorScheme() === "dark" ? "dark" : "light"];
}
