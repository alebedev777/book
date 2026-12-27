import { FamilyShop, SubscriptionPanel } from "./FamilyShop";
import { PortraitEditor } from "./PortraitEditor";
import { Library } from "./Library";
import type { BookWizard } from "./useBookWizard";
import { BooksPanel } from "./BooksPanel";
import { ProfilePanel } from "./ProfilePanel";
import { ReferralsPanel } from "./ReferralsPanel";
import { SuggestPanel } from "./SuggestPanel";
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
      {props.panel === "books" && <>
        {props.booksError && !props.books?.length && <p className="error" role="alert">{props.booksError}{" "}
          <button className="text-link" onClick={props.refreshBooks}>Обновить</button>
        </p>}
        {props.books && (props.books.length > 0 || !props.booksError) && (
          props.me?.store ? <Library wizard={props} /> : <BooksPanel initData={props.initData} books={props.books} />
        )}
      </>}
      {props.panel === "referrals" && props.referrals && (
        <ReferralsPanel data={props.referrals} link={props.me?.referral_link || ""} />
      )}
      {props.panel === "profile" && (
        <ProfilePanel
          me={props.me}
          generated={props.books?.length}
          initData={props.initData}
          onSuggest={props.onSuggest}
          onSubscription={props.openPlans}
        />
      )}
      {props.panel === "subscription" && !props.addingHero && <SubscriptionPanel wizard={props} />}
      {props.panel === "suggest" && (
        <SuggestPanel text={props.suggestion} setText={props.setSuggestion} initData={props.initData} onBack={props.onSuggestBack} onSent={props.onSuggestionSent} />
      )}

      {props.panel === null && props.step === "child_profile" && (
        <ChildProfileStep editing={props.childContext.editingProfile} profile={props.childContext.profile} onChange={props.childContext.setProfile}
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
          literalOnly={props.storyClass?.fact_stands}
          hint={props.storyClass?.hint || "Что происходит у вас"}
          register={props.register}
          onProblem={props.onProblem}
          onRegister={props.onRegister}
          canSend={props.canAdvance}
          onSend={props.goNext}
        />
      )}
      {(props.panel === null || props.addingHero) && props.step === "hero" && (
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
      {!props.panel && props.step === "shop" && props.me?.store && props.selectedCharacter &&
        <FamilyShop key={props.selectedCharacter.id} wizard={props} />}
      {!props.panel && props.editor && props.editPhotoUrl && <label className="check-line"><input
        type="checkbox" checked={props.editConsent} onChange={event => props.setEditConsent(event.target.checked)} />
        Разрешаю использовать новое фото. Прежние образы ребёнка будут удалены.</label>}
      {(props.panel === null || props.addingHero) && props.step === "photo" && (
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
          detailQuestion={props.storyClass?.fact_stands ? props.storyClass.hint : undefined}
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
          onReview={props.reviewFailedOrder}
          loading={props.loading}
          initData={props.initData}
        />
      )}
    </>
  );
}
