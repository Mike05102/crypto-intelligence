export function coverageReason(t, state) {
  return {
    insufficient_markets:t('基準の市場数に届いていません。', 'Too few markets met the criteria.'),
    not_published:t('提供元がこの項目を公表していません。', 'The provider did not publish this field.'),
    not_listed:t('提供元の銘柄一覧に見つかりません。', 'The asset is absent from the provider catalog.'),
    identity_unverified:t('提供元の銘柄と同一であることを確認できていません。', 'The provider asset identity is unverified.'),
    ticker_collision:t('同じティッカーが複数あり、速報値を特定できません。', 'A shared ticker prevents verification of the live quote.'),
    nonqualifying_method:t('複数市場から集計した観測値がありません。', 'A qualifying multi-market observation was unavailable.'),
    stale:t('配信時刻が鮮度基準を超えています。', 'The feed is older than the freshness limit.'),
    publisher_stale:t('提供元が古い観測と明示しています。', 'The provider marked the observation stale.'),
    transport_error:t('配信元への接続に失敗しました。', 'The feed could not be reached.'),
    rate_limited:t('配信元の取得回数制限に達しました。', 'The provider rate limit was reached.'),
    catalog_unavailable:t('銘柄照合に必要な一覧が利用できません。', 'The asset catalog required for verification is unavailable.'),
    invalid_observation:t('値か出典の検証に失敗しました。', 'The value or its provenance failed validation.'),
    invalid_response:t('配信形式の検証に失敗しました。', 'The feed format failed validation.'),
    invalid_time:t('提供時刻の検証に失敗しました。', 'The provider timestamp failed validation.'),
    license_unverified:t('配信の利用許諾を確認できません。', 'The feed’s reuse permission could not be verified.'),
  }[state] ?? t('確認済みの観測値がありません。', 'No verified observation is available.');
}
