/** État renvoyé par les actions serveur des formulaires. */
export interface FormState {
  error?: string;
  success?: string;
  /** Valeurs non sensibles à réafficher après une erreur (jamais les mots de passe). */
  values?: Record<string, string>;
}

export const initialFormState: FormState = {};
