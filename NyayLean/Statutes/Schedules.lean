import Std

/-!
# Repeals enacted in the 2023 and 2025 Repealing and Amending Acts

The key uses the scheduled Act year and number. The year in the short title
can differ, for example the Companies (Amendment) Act, 2017 is Act 1 of 2018.
Section 2 of Act 37 of 2023 repeals the First and Second Schedules. Section 2
of Act 37 of 2025 repeals only the First Schedule. Both Acts preserve the
matters set out in section 4. The other schedules contain amendments.

Primary texts:
https://www.indiacode.nic.in/bitstream/123456789/19719/1/A202337.pdf
https://www.indiacode.nic.in/bitstream/123456789/22046/1/A2025-37.pdf
-/

namespace NyayLean.Statutes

structure ScheduledAct where
  year : Nat
  number : Nat
  title : String
  deriving Repr

inductive Schedule where
  | first2023 | second2023 | first2025
  deriving Repr, DecidableEq

def first2023 : List ScheduledAct := [
  ⟨1850, 18, "The Judicial Officers Protection Act, 1850"⟩,
  ⟨1855, 28, "The Usury Laws Repeal Act, 1855"⟩,
  ⟨1857, 5, "The Oriental Gas Company Act, 1857"⟩,
  ⟨1867, 11, "The Oriental Gas Company Act, 1867"⟩,
  ⟨1871, 4, "The Coroners Act, 1871"⟩,
  ⟨1881, 16, "The Obstruction in Fairways Act, 1881"⟩,
  ⟨1885, 18, "The Land Acquisition (Mines) Act, 1885"⟩,
  ⟨1912, 13, "The Delhi Laws Act, 1912"⟩,
  ⟨1915, 7, "The Delhi Laws Act, 1915"⟩,
  ⟨1922, 22, "The Police (Incitement to Disaffection) Act, 1922"⟩,
  ⟨1923, 6, "The Cantonments (House Accommodation) Act, 1923"⟩,
  ⟨1934, 15, "The Sugar-cane Act, 1934"⟩,
  ⟨1941, 12, "The Delhi Restriction of Uses of Land Act, 1941"⟩,
  ⟨1950, 74, "The Telegraph Wires (Unlawful Possession) Act, 1950"⟩,
  ⟨1965, 44, "The Metal Corporation of India (Acquisition of Undertaking) Act, 1965"⟩,
  ⟨1974, 28, "The Coal Mines (Conservation and Development) Act, 1974"⟩,
  ⟨1976, 100, "The Metal Corporation (Nationalisation and Miscellaneous Provisions) Act, 1976"⟩,
  ⟨1982, 71, "The Andhra Scientific Company Limited (Acquisition and Transfer of Undertakings) Act, 1982"⟩,
  ⟨1983, 17, "The Delhi Motor Vehicles Taxation (Amendment) Act, 1983"⟩,
  ⟨1994, 13, "The Air Corporations (Transfer of Undertakings and Repeal) Act, 1994"⟩,
  ⟨2018, 1, "The Companies (Amendment) Act, 2017"⟩,
  ⟨2018, 8, "The Insolvency and Bankruptcy Code (Amendment) Act, 2018"⟩,
  ⟨2018, 21, "The Requisitioning and Acquisition of Immovable Property (Amendment) Act, 2018"⟩,
  ⟨2018, 23, "The Homoeopathy Central Council (Amendment) Act, 2018"⟩,
  ⟨2018, 26, "The Insolvency and Bankruptcy Code (Second Amendment) Act, 2018"⟩,
  ⟨2018, 27, "The Scheduled Castes and the Scheduled Tribes (Prevention of Atrocities) Amendment Act, 2018"⟩,
  ⟨2019, 6, "The Personal Laws (Amendment) Act, 2019"⟩,
  ⟨2019, 8, "The Special Economic Zones (Amendment) Act, 2019"⟩,
  ⟨2019, 11, "The Homoeopathy Central Council (Amendment) Act, 2019"⟩,
  ⟨2019, 14, "The Aadhaar and Other Laws (Amendment) Act, 2019"⟩,
  ⟨2019, 24, "The Right to Information (Amendment) Act, 2019"⟩,
  ⟨2019, 26, "The Insolvency and Bankruptcy Code (Amendment) Act, 2019"⟩,
  ⟨2019, 36, "The Public Premises (Eviction of Unauthorised Occupants) Amendment Act, 2019"⟩,
  ⟨2019, 37, "The Supreme Court (Number of Judges) Amendment Act, 2019"⟩,
  ⟨2020, 19, "The Salary, Allowances and Pension of Members of Parliament (Amendment) Act, 2020"⟩
]

def second2023 : List ScheduledAct := [
  ⟨2013, 5, "The Appropriation (Railways) Vote on Account Act, 2013"⟩,
  ⟨2013, 6, "The Appropriation (Railways) Act, 2013"⟩,
  ⟨2013, 7, "The Appropriation (Railways) No. 2 Act, 2013"⟩,
  ⟨2013, 8, "The Appropriation (Vote on Account) Act, 2013"⟩,
  ⟨2013, 9, "The Appropriation Act, 2013"⟩,
  ⟨2013, 10, "The Appropriation (No. 2) Act, 2013"⟩,
  ⟨2013, 15, "The Appropriation (Railways) No. 3 Act, 2013"⟩,
  ⟨2013, 16, "The Appropriation (No. 3) Act, 2013"⟩,
  ⟨2013, 21, "The Appropriation (No. 4) Act, 2013"⟩,
  ⟨2014, 2, "The Appropriation (No. 5) Act, 2013"⟩,
  ⟨2014, 3, "The Appropriation (Railways) No. 4 Act, 2013"⟩,
  ⟨2014, 4, "The Appropriation (Railways) Vote on Account Act, 2014"⟩,
  ⟨2014, 5, "The Appropriation (Railways) Act, 2014"⟩,
  ⟨2014, 12, "The Appropriation (Vote on Account) Act, 2014"⟩,
  ⟨2014, 13, "The Appropriation Act, 2014"⟩,
  ⟨2014, 21, "The Appropriation (Railways) No. 2 Act, 2014"⟩,
  ⟨2014, 22, "The Appropriation (Railways) No. 3 Act, 2014"⟩,
  ⟨2014, 23, "The Appropriation (No. 2) Act, 2014"⟩,
  ⟨2014, 24, "The Appropriation (No. 3) Act, 2014"⟩,
  ⟨2014, 38, "The Appropriation (No. 4) Act, 2014"⟩,
  ⟨2015, 6, "The Appropriation (Railways) Vote on Account Act, 2015"⟩,
  ⟨2015, 7, "The Appropriation (Railways) Act, 2015"⟩,
  ⟨2015, 8, "The Appropriation (Vote on Account) Act, 2015"⟩,
  ⟨2015, 9, "The Appropriation Act, 2015"⟩,
  ⟨2015, 13, "The Appropriation (Railways) No. 2 Act, 2015"⟩,
  ⟨2015, 15, "The Appropriation (No. 2) Act, 2015"⟩,
  ⟨2015, 24, "The Appropriation (Railways) No. 3 Act, 2015"⟩,
  ⟨2015, 25, "The Appropriation (No. 3) Act, 2015"⟩,
  ⟨2016, 7, "The Appropriation (No. 4) Act, 2015"⟩,
  ⟨2016, 8, "The Appropriation (No. 5) Act, 2015"⟩,
  ⟨2016, 14, "The Appropriation (Railways) Vote on Account Act, 2016"⟩,
  ⟨2016, 15, "The Appropriation (Railways) Act, 2016"⟩,
  ⟨2016, 19, "The Appropriation (Vote on Account) Act, 2016"⟩,
  ⟨2016, 20, "The Appropriation Act, 2016"⟩,
  ⟨2016, 26, "The Appropriation (Railways) No. 2 Act, 2016"⟩,
  ⟨2016, 29, "The Appropriation (No. 2) Act, 2016"⟩,
  ⟨2016, 46, "The Appropriation (No. 3) Act, 2016"⟩,
  ⟨2016, 50, "The Appropriation (No. 4) Act, 2016"⟩,
  ⟨2016, 51, "The Appropriation (No. 5) Act, 2016"⟩,
  ⟨2017, 8, "The Appropriation (Railways) Act, 2017"⟩,
  ⟨2017, 9, "The Appropriation (Railways) No. 2 Act, 2017"⟩
]

def first2025 : List ScheduledAct := [
  ⟨1886, 11, "The Indian Tramways Act, 1886"⟩,
  ⟨1976, 31, "The Levy Sugar Price Equalisation Fund Act, 1976"⟩,
  ⟨1978, 41, "The Britannia Engineering Company Limited (Mokameh Unit) and the Arthur Butler and Company (Muzaffarpore) Limited (Acquisition and Transfer of Undertakings) Act, 1978"⟩,
  ⟨1982, 36, "The Chaparmukh-Silghat Railway Line and the Katakhal-Lalabazar Railway Line (Nationalisation) Act, 1982"⟩,
  ⟨1984, 55, "The Hooghly Docking and Engineering Company Limited (Acquisition and Transfer of Undertakings) Act, 1984"⟩,
  ⟨1988, 44, "The Bharat Petroleum Corporation Limited (Determination of Conditions of Service of Employees) Act, 1988"⟩,
  ⟨2016, 3, "The Arbitration and Conciliation (Amendment) Act, 2015"⟩,
  ⟨2017, 1, "The Payment of Wages (Amendment) Act, 2017"⟩,
  ⟨2017, 3, "The Enemy Property (Amendment and Validation) Act, 2017"⟩,
  ⟨2017, 6, "The Maternity Benefit (Amendment) Act, 2017"⟩,
  ⟨2017, 11, "The Employee’s Compensation (Amendment) Act, 2017"⟩,
  ⟨2017, 30, "The Banking Regulation (Amendment) Act, 2017"⟩,
  ⟨2018, 7, "The National Bank for Agriculture and Rural Development (Amendment) Act, 2018"⟩,
  ⟨2018, 10, "The High Court and Supreme Court Judges (Salaries and Conditions of Service) Amendment Act, 2018"⟩,
  ⟨2018, 12, "The Payment of Gratuity (Amendment) Act, 2018"⟩,
  ⟨2018, 18, "The Specific Relief (Amendment) Act, 2018"⟩,
  ⟨2018, 19, "The State Banks (Repeal and Amendment) Act, 2018"⟩,
  ⟨2018, 20, "The Negotiable Instruments (Amendment) Act, 2018"⟩,
  ⟨2018, 28, "The Commercial Courts, Commercial Division and Commercial Appellate Division of High Courts (Amendment) Act, 2018"⟩,
  ⟨2019, 15, "The Central Universities (Amendment) Act, 2019"⟩,
  ⟨2019, 19, "The Protection of Human Rights (Amendment) Act, 2019"⟩,
  ⟨2019, 27, "The Airports Economic Regulatory Authority of India (Amendment) Act, 2019"⟩,
  ⟨2019, 32, "The Motor Vehicles (Amendment) Act, 2019"⟩,
  ⟨2019, 38, "The National Institute of Design (Amendment) Act, 2019"⟩,
  ⟨2019, 41, "The Chit Funds (Amendment) Act, 2019"⟩,
  ⟨2019, 43, "The Special Protection Group (Amendment) Act, 2019"⟩,
  ⟨2019, 48, "The Arms (Amendment) Act, 2019"⟩,
  ⟨2020, 1, "The Insolvency and Bankruptcy Code (Amendment) Act, 2020"⟩,
  ⟨2020, 4, "The Constitution (Scheduled Tribes) Order (Amendment) Act, 2020"⟩,
  ⟨2020, 13, "The Aircraft (Amendment) Act, 2020"⟩,
  ⟨2020, 17, "The Insolvency and Bankruptcy Code (Second Amendment) Act, 2020"⟩,
  ⟨2020, 18, "The Salaries and Allowances of Ministers (Amendment) Act, 2020"⟩,
  ⟨2020, 24, "The Homoeopathy Central Council (Amendment) Act, 2020"⟩,
  ⟨2020, 25, "The Indian Medicine Central Council (Amendment) Act, 2020"⟩,
  ⟨2020, 39, "The Banking Regulation (Amendment) Act, 2020"⟩,
  ⟨2021, 3, "The Arbitration and Conciliation (Amendment) Act, 2021"⟩,
  ⟨2021, 6, "The Insurance (Amendment) Act, 2021"⟩,
  ⟨2021, 8, "The Medical Termination of Pregnancy (Amendment) Act, 2021"⟩,
  ⟨2021, 15, "The Government of National Capital Territory of Delhi (Amendment) Act, 2021"⟩,
  ⟨2021, 21, "The Factoring Regulation (Amendment) Act, 2021"⟩,
  ⟨2021, 22, "The Coconut Development Board (Amendment) Act, 2021"⟩,
  ⟨2021, 26, "The Insolvency and Bankruptcy Code (Amendment) Act, 2021"⟩,
  ⟨2021, 27, "The Central Universities (Amendment) Act, 2021"⟩,
  ⟨2021, 28, "The Airports Economic Regulatory Authority of India (Amendment) Act, 2021"⟩,
  ⟨2021, 30, "The Deposit Insurance and Credit Guarantee Corporation (Amendment) Act, 2021"⟩,
  ⟨2021, 32, "The Constitution (Scheduled Tribes) Order (Amendment) Act, 2021"⟩,
  ⟨2021, 37, "The General Insurance Business (Nationalisation) Amendment Act, 2021"⟩,
  ⟨2021, 38, "The National Commission for Indian System of Medicine (Amendment) Act, 2021"⟩,
  ⟨2021, 39, "The National Commission for Homoeopathy (Amendment) Act, 2021"⟩,
  ⟨2021, 43, "The National Institute of Pharmaceutical Education and Research (Amendment) Act, 2021"⟩,
  ⟨2021, 44, "The High Court and Supreme Court Judges (Salaries and Conditions of Service) Amendment Act, 2021"⟩,
  ⟨2021, 49, "The Election Laws (Amendment) Act, 2021"⟩,
  ⟨2022, 8, "The Constitution (Scheduled Castes and Scheduled Tribes) Orders (Amendment) Act, 2022"⟩,
  ⟨2022, 9, "The Constitution (Scheduled Tribes) Order (Amendment) Act, 2022"⟩,
  ⟨2022, 10, "The Delhi Municipal Corporation (Amendment) Act, 2022"⟩,
  ⟨2022, 14, "The Weapons of Mass Destruction and their Delivery Systems (Prohibition of Unlawful Activities) Amendment Act, 2022"⟩,
  ⟨2022, 19, "The Energy Conservation (Amendment) Act, 2022"⟩,
  ⟨2022, 20, "The Constitution (Scheduled Castes and Scheduled Tribes) Orders (Second Amendment) Act, 2022"⟩,
  ⟨2022, 23, "The New Delhi International Arbitration Centre (Amendment) Act, 2022"⟩,
  ⟨2023, 1, "The Constitution (Scheduled Tribes) Order (Second Amendment) Act, 2022"⟩,
  ⟨2023, 2, "The Constitution (Scheduled Tribes) Order (Fourth Amendment) Act, 2022"⟩,
  ⟨2023, 9, "The Competition (Amendment) Act, 2023"⟩,
  ⟨2023, 11, "The Multi-State Co-operative Societies (Amendment) Act, 2023"⟩,
  ⟨2023, 12, "The Cinematograph (Amendment) Act, 2023"⟩,
  ⟨2023, 13, "The Constitution (Scheduled Tribes) Order (Amendment) Act, 2023"⟩,
  ⟨2023, 14, "The Constitution (Scheduled Tribes) Order (Second Amendment) Act, 2023"⟩,
  ⟨2023, 16, "The Mines and Minerals (Development and Regulation) Amendment Act, 2023"⟩,
  ⟨2023, 17, "The Offshore Areas Mineral (Development and Regulation) Amendment Act, 2023"⟩,
  ⟨2023, 19, "The Government of National Capital Territory of Delhi (Amendment) Act, 2023"⟩,
  ⟨2023, 27, "The Coastal Aquaculture Authority (Amendment) Act, 2023"⟩,
  ⟨2023, 36, "The Central Universities (Amendment) Act, 2023"⟩
]

def Schedule.effectiveDate : Schedule → String
  | .first2023 | .second2023 => "2023-12-17"
  | .first2025 => "2025-12-20"

def Schedule.rows : Schedule → List ScheduledAct
  | .first2023 => NyayLean.Statutes.first2023
  | .second2023 => NyayLean.Statutes.second2023
  | .first2025 => NyayLean.Statutes.first2025

/-- A successful result identifies the schedule that expressly repeals the Act.
A miss reports only the absence of evidence in these three schedules. -/
def scheduledRepeal (year number : Nat) : Option Schedule :=
  [Schedule.first2023, .second2023, .first2025].find? fun schedule =>
    schedule.rows.any fun row => row.year == year && row.number == number

theorem scheduledRowCounts :
    first2023.length = 35 ∧ second2023.length = 41 ∧ first2025.length = 71 := by
  decide

example : scheduledRepeal 1886 11 = some .first2025 := by decide
example : scheduledRepeal 2018 1 = some .first2023 := by decide
example : scheduledRepeal 2014 13 = some .second2023 := by decide
/-- The 2025 Act amended the CPC in its Second Schedule. -/
example : scheduledRepeal 1908 5 = none := by decide

end NyayLean.Statutes
