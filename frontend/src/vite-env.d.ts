/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" — працювати без бекенду на прикладах з docs/team/contract.md */
  readonly VITE_USE_MOCKS?: string;
  /** "full" (за замовч.) або "lite" — модель MediaPipe у живому режимі */
  readonly VITE_POSE_MODEL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
