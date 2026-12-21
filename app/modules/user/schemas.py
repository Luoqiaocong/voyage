from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, field_serializer, field_validator

from .auth import get_hashed_id, password_weak_reason


class UserIdentity(BaseModel):
    id: Annotated[int, Field(description="用户ID")]
    email: Annotated[EmailStr, Field(description="邮箱地址")]

class UserBaseRequest(BaseModel):
    """登录/注册共用的请求基类。

    密码这里**不写 min_length**，改为调用 password_weak_reason：
      · 写了 min_length 只能表达「长度不够」，而实际规则还有大小写与数字；
        长度够但缺大写时，Pydantic 放行，错误要等到 service 层才报，
        两条路径的提示不一致。
      · 更要紧的是：Pydantic 的报错会先被 422 处理器接管，
        而那个处理器原先一律返回 "Param Error"，用户完全不知道该怎么改。
      · 现在这里统一走同一条规则函数，异常消息即具体原因
        （「密码长度至少 8 位」/「密码需要包含大写字母」），
        前端直接展示 message 即可。
    """
    email: Annotated[EmailStr, Field(description="邮箱地址")]
    password: Annotated[str, Field(description="用户密码：至少 8 位，含大小写字母与数字")]

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        reason = password_weak_reason(v)
        if reason:
            # ValueError 的消息会被 Pydantic 放进 errors()[0]["msg"]，
            # 但不是我们想要的展示文案；真正的文案由 422 处理器按
            # value_error 分支给出。这里只负责「拦住」。
            raise ValueError(reason)
        return v

class UserProfileBase(BaseModel):
    """昵称/头像的**共用字段定义**，刻意不带长度约束。

    为什么不能在这里写 max_length：
      它同时被 UserInfo（**响应**模型）与 UserProfileUpdate（输入模型）继承。
      响应模型上用 Field(max_length=10) 会变成**读取时的校验** ——
      只要库里有一个超过 10 字的昵称（历史数据、后台导入、脚本写入都可能），
      该用户的 GET /users/info 就会 500，而前端登录后第一件事就是调它，
      等于账号直接不可用。实测已复现：昵称 'probe-admin'（11 字）触发
      ValidationError，接口返回 500 而非降级展示。

      长度约束应当只加在**输入**模型上（RegisterUserRequest 与
      UserProfileUpdate 各自声明），读取路径一律宽松。
    """
    username: Annotated[str | None, Field(description="昵称")] = None
    avatar: Annotated[str | None, Field(description="头像文件名（如 photographer.png）")] = None

class RegisterUserRequest(UserBaseRequest):
    username: Annotated[str, Field(description="用户昵称", min_length=2, max_length=10)]
    code: Annotated[str, Field(description="邮箱验证码", min_length=6, max_length=6)]

    @field_validator("code", mode="before")
    def strip_code(cls, value: str) -> str:
        return value.strip()
    
    model_config = {
                "json_schema_extra": {
                    "examples": [
                        {
                            "email": "admin@example.com",
                            "password": "1234567890",
                            "username": "admin",
                            "code": "123456"
                        }
                    ]
                }
            }
    
class LoginUserRequest(BaseModel):
    """用户登录请求：刻意不做密码复杂度校验。

    原因：登录时输错密码（少打字符、忘切大小写等）应统一交由 service 层
    走恒定时间哈希比对并返回「邮箱或密码错误」，既符合用户直觉，
    也避免在登录接口泄露密码策略或拦住历史弱密码账号。
    """
    email: Annotated[EmailStr, Field(description="邮箱地址")]
    password: Annotated[str, Field(description="用户密码", min_length=1)]

    model_config = {
                "json_schema_extra": {
                    "examples": [
                        {
                            "email": "admin@example.com",
                            "password": "Password123"
                        }
                    ]
                }
            }

class UserChangePasswordRequest(BaseModel):
    current_password: Annotated[str, Field(description="当前密码", min_length=1)]
    new_password: Annotated[str, Field(description="新密码：至少 8 位，含大小写字母与数字")]

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        reason = password_weak_reason(v)
        if reason:
            raise ValueError(reason)
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "current_password": "OldPassword1",
                    "new_password": "NewPassword2"
                }
            ]
        }
    }

class UserResetPasswordRequest(BaseModel):
    password: Annotated[str, Field(description="新密码：至少 8 位，含大小写字母与数字")]
    token: Annotated[str, Field(description="重置密码 临时Token")]

    @field_validator("password")
    @classmethod
    def _check_reset_password(cls, v: str) -> str:
        reason = password_weak_reason(v)
        if reason:
            raise ValueError(reason)
        return v


class UserDeleteAccountRequest(BaseModel):
    """注销账号二次确认。

    - 已绑定真实邮箱的账号：必须传 6 位邮箱验证码（code）；
    - 纯三方登录且未绑定真实邮箱的账号（隐私中继/占位邮箱无法收信）：
      传 confirm_text="确认注销" 完成二次确认。
    """

    code: Annotated[str, Field(description="邮箱验证码（真实邮箱账号必填）")] = ""
    confirm_text: Annotated[str, Field(description="纯三方未绑邮箱账号注销确认词")] = ""

    @field_validator("code", "confirm_text", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else ""

    model_config = {
        "json_schema_extra": {"examples": [{"code": "123456"}, {"confirm_text": "确认注销"}]}
    }


class UserBindEmailRequest(BaseModel):
    """纯三方未绑真实邮箱账号补绑真实邮箱（需验证码确认邮箱归属）。"""

    email: Annotated[EmailStr, Field(description="要绑定的真实邮箱")]
    code: Annotated[str, Field(description="邮箱验证码（6 位）", min_length=6, max_length=6)]

    @field_validator("code", mode="before")
    @classmethod
    def strip_code(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class UserInfo(UserProfileBase):
    id: Annotated[int, Field(description="用户ID")]
    # 响应模型对 email 保持宽松 str，避免 .invalid 占位邮箱在读取时触发 EmailStr 校验报错
    email: Annotated[str, Field(description="邮箱地址")]
    has_real_email: Annotated[bool, Field(description="是否已绑定可收信的真实邮箱")] = True
    oauth_providers: Annotated[list[str], Field(description="已绑定的第三方平台列表")] = Field(
        default_factory=list
    )
    # 只读回显：前端据此决定是否展示管理端入口。
    # 注意这里只「读」——写入路径被 SELF_EDITABLE_FIELDS 白名单挡住，
    # 用户无法通过 PATCH /users/info 修改这两个字段。
    role: Annotated[str, Field(description="角色：user / admin / super_admin")] = "user"
    is_active: Annotated[bool, Field(description="账号是否启用")] = True

    @field_serializer('id')
    def serialize_id(self, id: int):
        return get_hashed_id(id)

    model_config = {"from_attributes": True}
    
class UserProfileUpdate(UserProfileBase):
    """用户自助修改资料。

    长度约束必须声明在这里（而不是共用的 UserProfileBase），
    否则会变成响应模型的读取校验，详见 UserProfileBase 的说明。
    """
    username: Annotated[
        str | None,
        Field(description="昵称", min_length=2, max_length=10),
    ] = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"username": "newname"},
                {"avatar": "photographer.png"},
                {"username": "newname", "avatar": "photographer.png"},
            ]
        }
    }
    
class UserRefreshTokenRequest(BaseModel):
    refresh_token: Annotated[str, Field(description="Refresh Token", min_length=32, max_length=128)]