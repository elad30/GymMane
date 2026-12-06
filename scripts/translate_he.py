name: Auto Hebrew Sync & Build APK

on:
  schedule:
    - cron: '0 6 * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  sync-translate-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Fork
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Sync with Upstream InlitX/GymMane
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@https://github.com"
          git remote add upstream https://github.com
          git fetch upstream --tags
          git merge upstream/main --no-edit -X theirs || true

      - name: Check Upstream Release vs Our Release
        id: check
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          UPSTREAM_TAG=$(gh release list --repo InlitX/GymMane --limit 1 --json tagName -q '.[0].tagName')
          OUR_TAG=$(gh release list --limit 1 --json tagName -q '.[0].tagName' || echo "none")
          echo "upstream_tag=$UPSTREAM_TAG" >> $GITHUB_OUTPUT
          echo "our_tag=$OUR_TAG" >> $GITHUB_OUTPUT
          if [ "$UPSTREAM_TAG" != "$OUR_TAG" ] && [ -n "$UPSTREAM_TAG" ] || [ "${{ github.event_name }}" == "workflow_dispatch" ]; then
            echo "needs_build=true" >> $GITHUB_OUTPUT
          else
            echo "needs_build=false" >> $GITHUB_OUTPUT
          fi

      - name: Keep-Alive (Prevent 60-day inactivity disable)
        if: steps.check.outputs.needs_build == 'false'
        run: |
          date -u +"%Y-%m-%dT%H:%M:%SZ" > .last_checked
          git add .last_checked
          git diff --staged --quiet || (git commit -m "chore: keep-alive check" && git push)

      - name: Translate New Strings to Hebrew
        if: steps.check.outputs.needs_build == 'true'
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
        run: |
          echo -e "nameserver 8.8.8.8\nnameserver 1.1.1.1" | sudo tee /etc/resolv.conf > /dev/null
          python3 scripts/translate_he.py
          git add lib/l10n/app_he.arb
          git diff --staged --quiet || (git commit -m "chore: update Hebrew translation for ${{ steps.check.outputs.upstream_tag }}" && git push)

      - name: Setup Flutter
        if: steps.check.outputs.needs_build == 'true'
        uses: subosito/flutter-action@v2
        with:
          channel: 'stable'

      - name: Build Hebrew APK
        if: steps.check.outputs.needs_build == 'true'
        run: |
          flutter pub get
          flutter gen-l10n
          flutter build apk --release --split-per-abi

      - name: Publish Hebrew Release
        if: steps.check.outputs.needs_build == 'true'
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          APK_PATH=$(find build/app/outputs/flutter-apk/ -name "*arm64-v8a-release.apk" | head -n 1)
          gh release create "${{ steps.check.outputs.upstream_tag }}" "$APK_PATH" \
            --title "GymMane ${{ steps.check.outputs.upstream_tag }} (עברית)" \
            --notes "גרסה מתורגמת אוטומטית לעברית המבוססת על שחרור ${{ steps.check.outputs.upstream_tag }} של InlitX."
