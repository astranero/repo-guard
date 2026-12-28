class RepoGuard < Formula
  include Language::Python::Virtualenv

  desc "Local-first AI-native code quality, AppSec, Datalog IR & EU-CRA compliance workbench"
  homepage "https://github.com/astranero/repo-guard"
  url "https://github.com/astranero/repo-guard/archive/refs/tags/v4.0.0.tar.gz"
  sha256 "REPLACE_WITH_RELEASE_TARBALL_SHA256"
  license "MIT"
  head "https://github.com/astranero/repo-guard.git", branch: "main"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    output = shell_output("#{bin}/repo-guard --version")
    assert_match "repo-guard", output
  end
end
