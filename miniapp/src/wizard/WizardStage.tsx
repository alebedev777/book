import { FamilyShop, SubscriptionPanel } from "../shop/FamilyShop";
import { PortraitEditor } from "../shop/PortraitEditor";
import { Library } from "../shop/Library";
import type { BookWizard } from "./useBookWizard";
import { BooksPanel } from "../panels/BooksPanel";
import { ProfilePanel } from "../panels/ProfilePanel";
import { ReferralsPanel } from "../panels/ReferralsPanel";
import { SuggestPanel } from "../panels/SuggestPanel";
import { canEditHero, OWN_DOOR } from "./wizard";
import { WideComposeField } from "../ui/WideComposeField";
import { stylePreview } from "../lib/previews";
import { ChildProfileStep } from "../steps/ChildProfileStep";
import { NearPeopleStep } from "../steps/NearPeopleStep";
import { ClassStep } from "../steps/ClassStep";
import { ConfirmStep } from "../steps/ConfirmStep";
import { DetailStep } from "../steps/DetailStep";
import { DoorStep } from "../steps/DoorStep";
import { HeroStep } from "../steps/HeroStep";
import { OwnStep } from "../steps/OwnStep";
import { PhotoStep } from "../steps/PhotoStep";
import { WaitStep } from "../steps/WaitStep";
import { StyleGallery } from "../ui/StyleGallery";

export function WizardStage({ wizard }: { wizard: BookWizard }) {
  const { chrome, session, hero, story, context, panels } = wizard;
  const preview = story.styleId ? stylePreview(story.styleId) : undefined;
  const onBookFlow = chrome.panel === null;
  const onHeroOrPhoto = onBookFlow || chrome.addingHero;

  return (
    <>
      {chrome.panel === "books" && <>
        {session.booksError && !session.books?.length && <p className="error" role="alert">{session.booksError}{" "}
          <button className="text-link" onClick={session.refreshBooks}>Обновить</button>
        </p>}
        {session.books && (session.books.length > 0 || !session.booksError) && (
          session.me?.store ? <Library wizard={wizard} /> : <BooksPanel initData={session.initData} books={session.books} />
        )}
      </>}
      {chrome.panel === "referrals" && session.referrals && (
        <ReferralsPanel data={session.referrals} link={session.me?.referral_link || ""} />
      )}
      {chrome.panel === "profile" && (
        <ProfilePanel
          me={session.me}
          generated={session.books?.length}
          initData={session.initData}
          onSuggest={panels.onSuggest}
          onSubscription={wizard.shop.openPlans}
        />
      )}
      {chrome.panel === "subscription" && !chrome.addingHero && <SubscriptionPanel wizard={wizard} />}
      {chrome.panel === "suggest" && (
        <SuggestPanel text={panels.suggestion} setText={panels.setSuggestion} initData={session.initData} onBack={panels.onSuggestBack} onSent={panels.onSuggestionSent} />
      )}

      {onBookFlow && chrome.step === "child_profile" && (
        <ChildProfileStep editing={context.childContext.editingProfile} profile={context.childContext.profile} onChange={context.childContext.setProfile}
          loading={chrome.loading} onSkip={() => context.childContext.finishProfile(true)} />
      )}
      {onBookFlow && chrome.step === "near_people" && (
        <NearPeopleStep people={context.nearPeople} editor={context.childContext.personEditor}
          onEdit={context.childContext.setPersonEditor} onSave={context.childContext.savePerson}
          onDelete={context.childContext.removePerson} loading={chrome.loading} />
      )}
      {onBookFlow && chrome.step === "door" && (
        <>
          {session.me?.store && <div className="story-family">
            <small>{chrome.source === "free" ? "Мини-книга" : "Большая книга"}</small>
            <button type="button" className="text-link" onClick={() => context.onEditContext(hero.selectedCharacter, "child_profile")}>О ребёнке</button>
            <button type="button" className="text-link" onClick={() => context.onEditContext(hero.selectedCharacter, "near_people")}>Близкие</button>
          </div>}
          <DoorStep doors={session.doors} doorId={story.doorId} onChoose={story.onChooseDoor} />
        </>
      )}
      {onBookFlow && chrome.step === "class" && story.door && (
        <ClassStep
          door={story.door}
          conflict={story.conflict}
          classId={story.classId}
          whoId={story.whoId}
          whoCustom={story.whoCustom}
          sceneId={story.sceneId}
          sceneCustom={story.sceneCustom}
          onChooseClass={story.onChooseClass}
          onWho={story.onWho}
          onWhoCustom={story.onWhoCustom}
          onScene={story.onScene}
          onSceneCustom={story.onSceneCustom}
        >
          {story.classId === OWN_DOOR && <WideComposeField className="card-input" id="section-story"
            value={story.problem} onChange={story.onProblem} placeholder="О чём будет ваша история?"
            maxLength={2000} rows={2} growMax={160} onSend={chrome.goNext} canSend={chrome.canAdvance} sendLabel="Дальше" />}
          {story.storyClass?.detail_optional && !story.conflict && (
            <DetailStep key={story.classId} compact problem={story.problem} hint={story.storyClass.hint}
              register={story.register} literalOnly={story.storyClass.fact_stands}
              onRegister={story.onRegister} onProblem={story.onProblem} onSend={chrome.goNext} canSend={chrome.canAdvance} />
          )}
        </ClassStep>
      )}
      {onBookFlow && chrome.step === "own" && <OwnStep talk={story.talk} initData={session.initData} />}
      {onBookFlow && chrome.step === "detail" && (
        <DetailStep
          problem={story.problem}
          literalOnly={story.storyClass?.fact_stands}
          hint={story.storyClass?.hint || "Что происходит у вас"}
          register={story.register}
          onProblem={story.onProblem}
          onRegister={story.onRegister}
          canSend={chrome.canAdvance}
          onSend={chrome.goNext}
        />
      )}
      {onHeroOrPhoto && chrome.step === "hero" && (
        <HeroStep
          creating={hero.creating}
          hasSaved={hero.hasSaved}
          editor={hero.editor}
          savedCharacters={hero.savedCharacters}
          characterId={hero.characterId}
          childName={hero.childName}
          childAge={hero.childAge}
          editName={hero.editName}
          editAge={hero.editAge}
          editPhotoUrl={hero.editPhotoUrl}
          onChildName={hero.onChildName}
          onChildAge={hero.onChildAge}
          onEditName={hero.onEditName}
          onEditAge={hero.onEditAge}
          onEditPhoto={hero.onEditPhoto}
          onChooseLook={hero.onChooseLook}
          onChooseDraft={hero.onChooseDraft}
          canEdit={id => canEditHero(session.me, id)}
          onBeginEdit={hero.onBeginEdit}
          onAskDelete={hero.onAskDelete}
          onStartCreate={hero.onStartCreate}
          onEditContext={context.onEditContext}
        />
      )}
      {onBookFlow && chrome.step === "shop" && session.me?.store && hero.selectedCharacter &&
        <FamilyShop key={hero.selectedCharacter.id} wizard={wizard} />}
      {!chrome.panel && hero.editor && hero.editPhotoUrl && <label className="check-line"><input
        type="checkbox" checked={hero.editConsent} onChange={event => hero.setEditConsent(event.target.checked)} />
        Разрешаю использовать новое фото. Прежние образы ребёнка будут удалены.</label>}
      {onHeroOrPhoto && chrome.step === "photo" && (
        <PhotoStep photoUrl={hero.photoUrl} consent={hero.consent} onPhoto={hero.onPhoto} onConsent={hero.onConsent}
          hero={session.me?.store ? `${hero.childName.trim()} · возраст ${hero.childAge}` : undefined} />
      )}
      {onBookFlow && chrome.step === "style" && (
        <StyleGallery styles={session.styles} styleId={story.styleId} onSelect={story.onStyle} />
      )}
      {onBookFlow && chrome.source !== "free" && chrome.step === "style" && story.styleId && session.me?.store?.subscriptions.some(p => p.hero === hero.characterId) && hero.selectedCharacter &&
        <PortraitEditor child={hero.selectedCharacter} style={story.styleId} initData={session.initData} saved={session.refreshMe} />}
      {onBookFlow && chrome.step === "confirm" && (
        <ConfirmStep
          preview={preview}
          classTitle={story.classTitle}
          portraitUrl={story.portraitUrl}
          childName={hero.childName}
          childAge={hero.childAge}
          whoTitle={story.whoTitle}
          sceneTitle={story.sceneTitle}
          styleTitle={story.styleTitle}
          registerLabel={story.registerLabel}
          source={chrome.source}
          detailQuestion={story.storyClass?.fact_stands ? story.storyClass.hint : undefined}
          premise={story.storyClass?.detail_optional ? story.storyClass.promise : undefined}
          problem={story.own ? story.ownTheme : story.problem}
          ownTheme={story.own}
          creditsLeft={chrome.creditsLeft}
          paymentsEnabled={chrome.paymentsOn}
          offlineCatalog={chrome.offlineCatalog}
        />
      )}
      {onBookFlow && chrome.step === "wait" && chrome.order && (
        <WaitStep
          order={chrome.order}
          preview={preview}
          classTitle={story.classTitle}
          portraitUrl={story.portraitUrl}
          onAnother={story.onAnother}
          onReview={story.reviewFailedOrder}
          loading={chrome.loading}
          initData={session.initData}
        />
      )}
    </>
  );
}
