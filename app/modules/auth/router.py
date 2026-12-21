from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi_utils.cbv import cbv
from starlette import status

from app.core.route import UnifiedRoute
from app.shared.ratelimit import (
    CODE_IP_LIMIT,
    CODE_IP_WINDOW,
    RESET_IP_LIMIT,
    RESET_IP_WINDOW,
    rate_limit,
)

from .schemas import AccessTokenRequest, EmailCodeRequest, VerifyEmailRequest
from . import oauth
from .service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"], route_class=UnifiedRoute)


@router.get("/oauth/providers", summary="查询已启用的第三方登录平台")
async def oauth_providers():
    return {"providers": oauth.list_configured_providers()}


@router.post("/oauth/exchange", summary="第三方登录一次性 code 换 token")
async def oauth_exchange(payload: dict):
    return await oauth.exchange(str(payload.get("code", "")))


@router.get("/{provider}/login", summary="第三方 OAuth 登录跳转")
async def oauth_login(provider: oauth.ProviderName):
    return oauth.login_redirect(provider)


@router.get("/{provider}/callback", summary="第三方 OAuth 登录回调")
async def oauth_callback(
    provider: oauth.ProviderName,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db=Depends(oauth.get_db),
):
    return await oauth.callback(provider, code=code, state=state, error=error, db=db)


@cbv(router)
class AuthRouterAPI:

    service: AuthService = Depends()

    @router.post("/code", status_code=status.HTTP_200_OK, summary="颁发Code", dependencies=[Depends(rate_limit("send_code", CODE_IP_LIMIT, CODE_IP_WINDOW))])
    async def send_code(self, verify_req: VerifyEmailRequest, background: BackgroundTasks):
        # background 交给 service：邮件投递若超过快速等待窗口，
        # 就转到这里继续，请求不必陪着 SMTP 一起等
        return await self.service.send_code(verify_req.email, background)

    @router.post("/reset-token", status_code=status.HTTP_200_OK, summary="颁发ResetToken", dependencies=[Depends(rate_limit("reset_token", RESET_IP_LIMIT, RESET_IP_WINDOW))])
    async def reset_token(self, req: EmailCodeRequest):
        return await self.service.issue_reset_token(req.email, req.code)
    
    @router.post("/refresh", status_code=status.HTTP_200_OK, summary="颁发AccessToken")
    async def access_token(self, req: AccessTokenRequest):
        return await self.service.issue_access_token(req.refresh_token)
    
