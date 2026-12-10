import Std

/-!
# Bankers' Books Evidence Act, 2026, §§2(1)(c) and 3

Gazette text, Act 15 of 2026:
https://financialservices.gov.in/sites/default/files/Act-Policies/2026-11/Bankers-Books-Evidence-Act--2026.pdf
Commencement under §1(2) on 1 October 2026:
https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2309122&lang=2&reg=48
-/

namespace NyayLean.Statutes.BankersBooks

inductive OriginalBook where
  | physical | otherStorage
  deriving Repr, DecidableEq

inductive CopyMedium where
  | paper | electronic
  deriving Repr, DecidableEq

inductive CertificateForm where
  | firstSchedule | secondSchedule
  deriving Repr, DecidableEq

/-- §2(1)(c) and §3(1)–(2) assign the form by the mode in which the bank
maintains the book. Printing a copy retrieved from digital storage is
expressly contemplated by §2(1)(c)(ii). -/
def certificateFor (book : OriginalBook) (_copy : CopyMedium) : CertificateForm :=
  match book with
  | .physical => .firstSchedule
  | .otherStorage => .secondSchedule

theorem digitalBookPrintedOnPaper :
    certificateFor .otherStorage .paper = .secondSchedule := rfl

inductive SigningOfficer where
  | branchHead | officeHead | otherDulyAuthorised | other
  deriving Repr, DecidableEq

structure SignatureDetails where
  dated : Bool
  signedOrAuthenticatedAsPrescribed : Bool
  officer : SigningOfficer
  fullNameShown : Bool
  officialDesignationShown : Bool

/-- §3(3), common to both schedules. Assesses the signature requirements
only. The contents required by the applicable subsection remain independent. -/
def meetsSignatureRequirements (details : SignatureDetails) : Bool :=
  details.dated && details.signedOrAuthenticatedAsPrescribed &&
    decide (details.officer ≠ .other) && details.fullNameShown && details.officialDesignationShown

theorem omissionOfDesignationDefeatsSignatureRequirements (details : SignatureDetails)
    (h : details.officialDesignationShown = false) : meetsSignatureRequirements details = false := by
  simp [meetsSignatureRequirements, h]

end NyayLean.Statutes.BankersBooks
