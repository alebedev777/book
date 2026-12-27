import { SubscriptionPanel } from "../shop/FamilyShop";
import { Library } from "../shop/Library";
import type { BookWizard } from "./useBookWizard";
import { BooksPanel } from "../panels/BooksPanel";
import { ProfilePanel } from "../panels/ProfilePanel";
import { ReferralsPanel } from "../panels/ReferralsPanel";
import { SuggestPanel } from "../panels/SuggestPanel";

export function WizardPanels({ wizard }: { wizard: BookWizard }) {
  const { chrome, session, panels } = wizard;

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
    </>
  );
}
