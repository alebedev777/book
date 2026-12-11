import type { BookCard, Character, Door, Me, Order, Referrals, Style } from "./api";
import { BooksPanel, ProfilePanel, ReferralsPanel, SuggestPanel } from "./panels";
import { stylePreview } from "./previews";
import { ClassStep } from "./steps/ClassStep";
import { ConfirmStep } from "./steps/ConfirmStep";
import { DetailStep } from "./steps/DetailStep";
import { DoorStep } from "./steps/DoorStep";
import { HeroStep } from "./steps/HeroStep";
import type { useOwnTalk } from "./ownTalk";
import { OwnStep } from "./steps/OwnStep";
import { PhotoStep } from "./steps/PhotoStep";
import { WaitStep } from "./steps/WaitStep";
import { StyleGallery } from "./StyleGallery";
import type { Register, Scene, Step } from "./wizard";
import type { Panel } from "./WizardChrome";

type Talk = ReturnType<typeof useOwnTalk>;

export function WizardStage(props: {
  panel: Panel | null;
  step: Step;
  initData: string;
  books: BookCard[] | null;
  booksError: string | null;
  referrals: Referrals | null;
  me: Me | null;
  doors: Door[];
  styles: Style[];
  doorId: string | null;
  door: Door | null;
  classId: string | null;
  whoId: string | null;
  whoCustom: string;
  sceneId: Scene | null;
  sceneCustom: string;
  talk: Talk;
  problem: string;
  register: Register;
  creating: boolean;
  hasSaved: boolean;
  editor: Character | null;
  savedCharacters: Character[];
  characterId: string | null;
  pickedStyleId: string | null;
  childName: string;
  childAge: string;
  editName: string;
  editAge: string;
  editPhoto: File | null;
  editPhotoUrl: string | null;
  photoUrl: string | null;
  consent: boolean;
  styleId: string | null;
  classTitle: string;
  portraitUrl: string | null;
  whoTitle?: string;
  sceneTitle?: string;
  styleTitle?: string;
  registerLabel: string;
  ownTheme: string;
  own: boolean;
  creditsLeft: boolean;
  paymentsOn: boolean;
  offlineCatalog: boolean;
  order: Order | null;
  onChooseDoor: (id: string) => void;
  onChooseClass: (id: string) => void;
  onWho: (id: string) => void;
  onWhoCustom: (value: string) => void;
  onScene: (id: Scene) => void;
  onSceneCustom: (value: string) => void;
  onProblem: (value: string) => void;
  onRegister: (value: Register) => void;
  onChildName: (value: string) => void;
  onChildAge: (value: string) => void;
  onEditName: (value: string) => void;
  onEditAge: (value: string) => void;
  onEditPhoto: (file: File | null) => void;
  onChooseLook: (character: Character, style: string) => void;
  onChooseDraft: (character: Character) => void;
  onBeginEdit: (character: Character) => void;
  onAskDelete: (id: string | null) => void;
  onStartCreate: () => void;
  onPhoto: (file: File | null) => void;
  onConsent: (value: boolean) => void;
  onStyle: (id: string) => void;
  onSuggest: () => void;
  onSuggestBack: () => void;
  onAnother: () => void;
}) {
  const preview = props.styleId ? stylePreview(props.styleId) : undefined;
  return (
    <>
      {props.panel === "books" && props.books && (
        <BooksPanel initData={props.initData} books={props.books} loadError={props.booksError} />
      )}
      {props.panel === "referrals" && props.referrals && (
        <ReferralsPanel data={props.referrals} link={props.me?.referral_link || ""} />
      )}
      {props.panel === "profile" && props.books && (
        <ProfilePanel me={props.me} generated={props.books.length} onSuggest={props.onSuggest} />
      )}
      {props.panel === "suggest" && <SuggestPanel initData={props.initData} onBack={props.onSuggestBack} />}

      {props.panel === null && props.step === "door" && (
        <DoorStep doors={props.doors} doorId={props.doorId} onChoose={props.onChooseDoor} />
      )}
      {props.panel === null && props.step === "class" && props.door && (
        <ClassStep
          door={props.door}
          classId={props.classId}
          whoId={props.whoId}
          whoCustom={props.whoCustom}
          sceneId={props.sceneId}
          sceneCustom={props.sceneCustom}
          onChooseClass={props.onChooseClass}
          onWho={props.onWho}
          onWhoCustom={props.onWhoCustom}
          onScene={props.onScene}
          onSceneCustom={props.onSceneCustom}
        />
      )}
      {props.panel === null && props.step === "own" && <OwnStep talk={props.talk} initData={props.initData} />}
      {props.panel === null && props.step === "detail" && (
        <DetailStep
          problem={props.problem}
          hint={props.door?.classes.find((item) => item.id === props.classId)?.hint || "Что происходит у вас"}
          register={props.register}
          onProblem={props.onProblem}
          onRegister={props.onRegister}
        />
      )}
      {props.panel === null && props.step === "hero" && (
        <HeroStep
          creating={props.creating}
          hasSaved={props.hasSaved}
          editor={props.editor}
          savedCharacters={props.savedCharacters}
          characterId={props.characterId}
          pickedStyleId={props.pickedStyleId}
          childName={props.childName}
          childAge={props.childAge}
          editName={props.editName}
          editAge={props.editAge}
          editPhoto={props.editPhoto}
          editPhotoUrl={props.editPhotoUrl}
          onChildName={props.onChildName}
          onChildAge={props.onChildAge}
          onEditName={props.onEditName}
          onEditAge={props.onEditAge}
          onEditPhoto={props.onEditPhoto}
          onChooseLook={props.onChooseLook}
          onChooseDraft={props.onChooseDraft}
          onBeginEdit={props.onBeginEdit}
          onAskDelete={props.onAskDelete}
          onStartCreate={props.onStartCreate}
        />
      )}
      {props.panel === null && props.step === "photo" && (
        <PhotoStep photoUrl={props.photoUrl} consent={props.consent} onPhoto={props.onPhoto} onConsent={props.onConsent} />
      )}
      {props.panel === null && props.step === "style" && (
        <StyleGallery styles={props.styles} styleId={props.styleId} onSelect={props.onStyle} />
      )}
      {props.panel === null && props.step === "confirm" && (
        <ConfirmStep
          preview={preview}
          classTitle={props.classTitle}
          portraitUrl={props.portraitUrl}
          childName={props.childName}
          childAge={props.childAge}
          door={props.door}
          whoTitle={props.whoTitle}
          sceneTitle={props.sceneTitle}
          styleTitle={props.styleTitle}
          registerLabel={props.registerLabel}
          me={props.me}
          problem={props.own ? props.ownTheme : props.problem}
          ownTheme={props.own}
          creditsLeft={props.creditsLeft}
          paymentsEnabled={props.paymentsOn}
          offlineCatalog={props.offlineCatalog}
        />
      )}
      {props.panel === null && props.step === "wait" && props.order && (
        <WaitStep
          order={props.order}
          preview={preview}
          classTitle={props.classTitle}
          portraitUrl={props.portraitUrl}
          onAnother={props.onAnother}
        />
      )}
    </>
  );
}