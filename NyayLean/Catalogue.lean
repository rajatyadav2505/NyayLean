import NyayLean.Generated.Catalogue
import NyayLean.Catalogue.Directory

namespace NyayLean.Catalogue

/-- Resolve an acquired catalogue record against the committed snapshot. -/
def resolveSnapshot : SourceRow → Except String Reference := resolve snapshot

end NyayLean.Catalogue
