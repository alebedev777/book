import { FamilyShop } from "./FamilyShop";
import { PortraitEditor } from "./PortraitEditor";
import { Library } from "./Library";
import { rub } from "./shop";
import type { BookWizard } from "./useBookWizard";
import { BooksPanel, ProfilePanel, ReferralsPanel, SuggestPanel } from "./panels";
import { canEditHero, OWN_DOOR } from "./wizard";
import { WideComposeField } from "./WideComposeField";
import { stylePreview } from "./previews";
import { ChildProfileStep } from "./steps/ChildProfileStep";
import { NearPeopleStep } from "./steps/NearPeopleStep";
import { ClassStep } from "./steps/ClassStep";
import { ConfirmStep } from "./steps/ConfirmStep";
import { DetailStep } from "./steps/DetailStep";
import { DoorStep } from "./steps/DoorStep";
import { HeroStep } from "./steps/HeroStep";
import { OwnStep } from "./steps/OwnStep";
import { PhotoStep } from "./steps/PhotoStep";
import { WaitStep } from "./steps/WaitStep";
import { StyleGallery } from "./StyleGallery";

export function WizardStage({ wizard }: { wizard: BookWizard }) {
  const props = wizard;
  const preview = props.styleId ? stylePreview(props.styleId) : undefined;
  return (
    <>
      {props.panel === "books" && props.books && (
        props.me?.store ? <Library wizard={props} /> : <BooksPanel initData={props.initData} books={props.books} loadError={props.booksError} />
      )}
      {props.panel === "referrals" && props.referrals && (
        <ReferralsPanel data={props.referrals} link={props.me?.referral_link || ""} />
      )}
      {props.panel === "profile" && props.books && (
        <ProfilePanel
          me={props.me}
          generated={props.books.length}
          initData={props.initData}
          onSuggest={props.onSuggest}
          onPrint={() => props.openPanel("books")}
        />
      )}
      {props.panel === "suggest" && (
        <SuggestPanel initData={props.initData} onBack={props.onSuggestBack} onSent={props.onSuggestionSent} />
      )}

      {props.panel === null && props.step === "child_profile" && (
        <ChildProfileStep profile={props.childContext.profile} onChange={props.childContext.setProfile}
          loading={props.loading} onSkip={() => props.childContext.finishProfile(true)} />
      )}
      {props.panel === null && props.step === "near_people" && (
        <NearPeopleStep people={props.nearPeople} editor={props.childContext.personEditor}
          onEdit={props.childContext.setPersonEditor} onSave={props.childContext.savePerson}
          onDelete={props.childContext.removePerson} loading={props.loading} />
      )}
      {props.panel === null && props.step === "door" && (
        <>
          {props.me?.store && <div className="story-family">
            <small>{props.source === "free" ? "Мини-книга" : "Большая книга"}</small>
            <button type="button" className="text-link" onClick={() => props.onEditContext(props.selectedCharacter, "child_profile")}>О ребёнке</button>
            <button type="button" className="text-link" onClick={() => props.onEditContext(props.selectedCharacter, "near_people")}>Близкие</button>
          </div>}
          <DoorStep doors={props.doors} doorId={props.doorId} onChoose={props.onChooseDoor} />
        </>
      )}
      {props.panel === null && props.step === "class" && props.door && (
        <ClassStep
          door={props.door}
          conflict={props.conflict}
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
        >
          {props.classId === OWN_DOOR && <WideComposeField className="card-input" id="section-story"
            value={props.problem} onChange={props.onProblem} placeholder="О чём будет ваша история?"
            maxLength={2000} rows={2} growMax={160} onSend={props.goNext} canSend={props.canAdvance} sendLabel="Дальше" />}
          {props.storyClass?.detail_optional && !props.conflict && (
            <DetailStep key={props.classId} compact problem={props.problem} hint={props.storyClass.hint}
              register={props.register} literalOnly={props.storyClass.fact_stands}
              onRegister={props.onRegister} onProblem={props.onProblem} onSend={props.goNext} canSend={props.canAdvance} />
          )}
        </ClassStep>
      )}
      {props.panel === null && props.step === "own" && <OwnStep talk={props.talk} initData={props.initData} />}
      {props.panel === null && props.step === "detail" && (
        <DetailStep
          problem={props.problem}
          hint={props.door?.classes.find((item) => item.id === props.classId)?.hint || "Что происходит у вас"}
          register={props.register}
          onProblem={props.onProblem}
          onRegister={props.onRegister}
          canSend={props.canAdvance}
          onSend={props.goNext}
        />
      )}
      {props.panel === null && props.step === "hero" && (
        <HeroStep
          creating={props.creating}
          hasSaved={props.hasSaved}
          editor={props.editor}
          savedCharacters={props.savedCharacters}
          characterId={props.characterId}
          childName={props.childName}
          childAge={props.childAge}
          editName={props.editName}
          editAge={props.editAge}
          editPhotoUrl={props.editPhotoUrl}
          onChildName={props.onChildName}
          onChildAge={props.onChildAge}
          onEditName={props.onEditName}
          onEditAge={props.onEditAge}
          onEditPhoto={props.onEditPhoto}
          onChooseLook={props.onChooseLook}
          onChooseDraft={props.onChooseDraft}
          canEdit={id => canEditHero(props.me, id)}
          onBeginEdit={props.onBeginEdit}
          onAskDelete={props.onAskDelete}
          onStartCreate={props.onStartCreate}
          onEditContext={props.onEditContext}
        />
      )}
      {!props.panel && props.storefront && props.selectedCharacter &&
        <FamilyShop key={props.selectedCharacter.id} wizard={props} />}
      {!props.panel && props.step === "hero" && props.creating && props.me?.store &&
        <p className="quiet">Мини-книга — 4 страницы бесплатно {props.me.store.interval === "P1M" ? "раз в месяц" : props.me.store.interval === "P1D" ? "раз в день" : "с перерывом " + props.me.store.interval.slice(1,-1) + (props.me.store.interval.endsWith("M") ? " мес." : " дн.")}. {props.me.store.prices.single &&
          <>Большая книга — {rub(props.me.store.prices.single)}. </>}
          {props.me.store.prices.subscription && <>30 ежедневных книг — {rub(props.me.store.prices.subscription)}.</>}</p>}
      {!props.panel && props.editor && props.editPhotoUrl && <label className="check-line"><input
        type="checkbox" checked={props.editConsent} onChange={event => props.setEditConsent(event.target.checked)} />
        Разрешаю использовать новое фото. Прежние образы ребёнка будут удалены.</label>}
      {props.panel === null && props.step === "photo" && (
        <PhotoStep photoUrl={props.photoUrl} consent={props.consent} onPhoto={props.onPhoto} onConsent={props.onConsent}
          hero={props.me?.store ? `${props.childName.trim()} · возраст ${props.childAge}` : undefined} />
      )}
      {props.panel === null && props.step === "style" && (
        <StyleGallery styles={props.styles} styleId={props.styleId} onSelect={props.onStyle} />
      )}
      {!props.panel && props.source !== "free" && props.step === "style" && props.styleId && props.me?.store?.subscriptions.some(p => p.hero === props.characterId) && props.selectedCharacter &&
        <PortraitEditor child={props.selectedCharacter} style={props.styleId} initData={props.initData} saved={props.refreshMe} />}
      {props.panel === null && props.step === "confirm" && (
        <ConfirmStep
          preview={preview}
          classTitle={props.classTitle}
          portraitUrl={props.portraitUrl}
          childName={props.childName}
          childAge={props.childAge}
          whoTitle={props.whoTitle}
          sceneTitle={props.sceneTitle}
          styleTitle={props.styleTitle}
          registerLabel={props.registerLabel}
          source={props.source}
          premise={props.storyClass?.detail_optional ? props.storyClass.promise : undefined}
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
