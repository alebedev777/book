import type { RefObject } from "react";
import type { BookCard, Character, Door, Me, Order, Referrals, Style } from "../api/api";
import type { NearPerson, Period, Store, StoryClass } from "../api/apiTypes";
import type { BookProduct } from "../shop/BookPacks";
import type { BookSource } from "../api/orderForm";
import type { useChildContext } from "./useChildContext";
import type { useOwnTalk } from "./ownTalk";
import type { Register, Scene, Step } from "./wizard";
import type { Panel } from "../ui/WizardChrome";

export type ChildContextState = ReturnType<typeof useChildContext>;
export type OwnTalk = ReturnType<typeof useOwnTalk>;
export type ScheduleDraft = Pick<Period, "style" | "clock" | "theme" | "send">;

export type WizardChromeState = {
  profileReady: boolean;
  profileError: string;
  retryProfile: () => void;
  panel: Panel | null;
  panelWait: Panel | null;
  addingHero: boolean;
  step: Step;
  flow: Step[];
  stepNumber: number | null;
  stepCount: number;
  copy: { title: string; lede: string };
  error: string | null;
  loading: boolean;
  order: Order | null;
  suggestionThanks: boolean;
  stageRef: RefObject<HTMLElement | null>;
  clientName: string;
  clientPhoto: string | null;
  showBack: boolean;
  canAdvance: boolean;
  canSave: boolean;
  creditsLeft: boolean;
  source: BookSource;
  paymentsOn: boolean;
  offlineCatalog: boolean;
  goNext: () => void;
  goBack: () => void;
  openPanel: (panel: Panel) => void;
  showFlow: () => void;
  closeEditor: () => void;
  saveEdit: () => Promise<void>;
};

export type WizardSession = {
  initData: string;
  me: Me | null;
  doors: Door[];
  styles: Style[];
  books: BookCard[] | null;
  booksError: string | null;
  referrals: Referrals | null;
  refreshMe: () => void;
  refreshBooks: () => Promise<void> | void;
  updateStore: (store: Store) => void;
};

export type WizardHero = {
  creating: boolean;
  hasSaved: boolean;
  editor: Character | null;
  savedCharacters: Character[];
  selectedCharacter: Character | null;
  characterId: string | null;
  childName: string;
  childAge: string;
  editName: string;
  editAge: string;
  editPhotoUrl: string | null;
  photoUrl: string | null;
  consent: boolean;
  editConsent: boolean;
  setEditConsent: (value: boolean) => void;
  deleting: Character | null;
  onAskDelete: (id: string | null) => void;
  removeHero: (character: Character) => Promise<void>;
  onChildName: (value: string) => void;
  onChildAge: (value: string) => void;
  onEditName: (value: string) => void;
  onEditAge: (value: string) => void;
  onEditPhoto: (file: File | null) => void;
  onChooseLook: (character: Character, style: string) => void;
  onChooseDraft: (character: Character) => void;
  onBeginEdit: (character: Character) => void;
  onStartCreate: () => void;
  onPhoto: (file: File | null) => void;
  onConsent: (value: boolean) => void;
};

export type WizardStory = {
  doorId: string | null;
  door: Door | null;
  classId: string | null;
  conflict: string | undefined;
  storyClass: StoryClass | null;
  whoId: string | null;
  whoCustom: string;
  sceneId: Scene | null;
  sceneCustom: string;
  talk: OwnTalk;
  problem: string;
  register: Register;
  styleId: string | null;
  classTitle: string;
  portraitUrl: string | null;
  whoTitle: string | undefined;
  sceneTitle: string | undefined;
  styleTitle: string | undefined;
  registerLabel: string;
  ownTheme: string;
  own: boolean;
  onChooseDoor: (id: string) => void;
  onChooseClass: (id: string) => void;
  onWho: (id: string) => void;
  onWhoCustom: (value: string) => void;
  onScene: (id: Scene) => void;
  onSceneCustom: (value: string) => void;
  onProblem: (value: string) => void;
  onRegister: (value: Register) => void;
  onStyle: (id: string) => void;
  onAnother: () => void;
  reviewFailedOrder: () => Promise<void>;
};

export type WizardShop = {
  plan: "single" | "subscription" | null;
  setPlan: (plan: "single" | "subscription" | null) => void;
  bookProduct: BookProduct;
  setBookProduct: (product: BookProduct) => void;
  scheduleDrafts: Record<string, ScheduleDraft | undefined>;
  setScheduleDrafts: (
    next: Record<string, ScheduleDraft | undefined> | ((all: Record<string, ScheduleDraft | undefined>) => Record<string, ScheduleDraft | undefined>),
  ) => void;
  startBook: (choice: BookSource, fromPhoto?: boolean) => void;
  openPaidBook: (child: Character) => void;
  openPlans: () => void;
};

export type WizardLibrary = {
  pickedBooks: string[];
  setPickedBooks: (ids: string[]) => void;
  voicePack: number;
  setVoicePack: (pack: number) => void;
  printBook: BookCard | undefined;
  setPrinting: (id: string | null) => void;
};

export type WizardContext = {
  childContext: ChildContextState;
  nearPeople: NearPerson[];
  onEditContext: (character: Character | null, next: "child_profile" | "near_people") => void;
};

export type WizardPanels = {
  suggestion: string;
  setSuggestion: (value: string) => void;
  onSuggest: () => void;
  onSuggestBack: () => void;
  onSuggestionSent: () => void;
};

export type BookWizard = {
  chrome: WizardChromeState;
  session: WizardSession;
  hero: WizardHero;
  story: WizardStory;
  shop: WizardShop;
  library: WizardLibrary;
  context: WizardContext;
  panels: WizardPanels;
};

export type ShopWizard = Pick<BookWizard, "session" | "hero" | "shop" | "chrome" | "context">;
export type LibraryWizard = Pick<BookWizard, "session" | "library" | "chrome">;
